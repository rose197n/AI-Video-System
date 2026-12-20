"""Prepare the locked environment directly on Modal CPU, without Docker/registry."""
from pathlib import Path
import re
import shutil

from preflight.step3c4.core import ROOT as LOCKED, sha_file
from .config import ROOT


def stage_context(directory):
    """An explicit source-only allowlist; never upload caches or credentials."""
    import json
    spec = json.loads((ROOT/'locked-payload.json').read_text())
    directory = Path(directory)
    for f in spec['files']:
        source = LOCKED/f['path']
        if sha_file(source) != f['sha256']:
            raise ValueError('LOCKED_SOURCE_CHANGED')
        dest = directory/f['path']
        dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(source,dest)
    # Bootstrap only. Heavy installation runs in a separately bounded CPU step.
    original = (LOCKED/'runtime/Dockerfile').read_text()
    lines = original.splitlines()
    selected = [next(x for x in lines if x.startswith('FROM '))]
    add = next(x for x in lines if x.startswith('ADD --checksum=') and '/tmp/python.tar.gz' in x)
    match = re.fullmatch(r'ADD --checksum=sha256:([0-9a-f]{64}) (https://\S+) (/tmp/python.tar.gz)',add)
    if not match:
        raise ValueError('PYTHON_BOOTSTRAP_CHANGED')
    checksum,url,target = match.groups()
    selected += [f'ADD {url} {target}',f"RUN echo '{checksum}  {target}' | sha256sum -c -",
                 next(x for x in lines if x.startswith('RUN mkdir -p /opt/cpython')),
                 next(x for x in lines if x.startswith('ENV PATH=')),
                 'COPY . /opt/step3c4']
    selected += [x for x in lines if x.startswith(('ENV PYTHONPATH=','ENV HF_HUB_OFFLINE='))]
    # Both local namespace and existing container entry point can find the same
    # immutable files. A symlink does not create another payload/weight copy.
    selected += ['RUN mkdir -p /opt/preflight && ln -s /opt/step3c4 /opt/preflight/step3c4', 'WORKDIR /work']
    (directory/'ModalBootstrap.Dockerfile').write_text('\n'.join(selected)+'\n')
    return directory/'ModalBootstrap.Dockerfile'


def define_image(modal, context, plan, key, expires_at):
    from .install import install_runtime
    image = modal.Image.from_dockerfile(str(Path(context)/'ModalBootstrap.Dockerfile'),
                context_dir=str(context),gpu=None,platform='linux/amd64',secrets=[])
    # Only known source files, not the entire workspace. No automatic source
    # inference or hidden local Docker/registry push operation.
    for name in ['__init__.py','install.py','guard.py']:
        image = image.add_local_file(str(ROOT/name),'/opt/preflight/longcat_cost/'+name,copy=True)
    image = image.run_function(install_runtime,gpu=None,cpu=2,memory=8192,
                              timeout=1650,secrets=[],include_source=False,
                              kwargs=dict(guard_dict=plan['controls']['replay_dict'],key=key,expires_at=expires_at,
                                  runtime_fingerprint=plan['runtime_fingerprint'],adapter_fingerprint=plan['cost_bundle'],
                                  environment=plan['controls']['environment']))
    return image.add_local_file(str(ROOT/'remote.py'),'/opt/preflight/longcat_cost/remote.py',copy=True)

def builder_functions(image):
    """Pinned SDK 1.7.0 private dependency graph; fail before build if absent."""
    seen=set();functions=[]
    def walk(obj):
        if id(obj) in seen:return
        seen.add(id(obj))
        if hasattr(obj,'get_current_stats'):
            functions.append(obj);return
        dependencies=getattr(obj,'_deps_',None)
        if callable(dependencies):
            for child in dependencies():walk(child)
    walk(image)
    if len(functions)!=1:raise ValueError('PINNED_SDK_BUILDER_HANDLE_REQUIRED')
    return functions
