"""Real future Modal adapter. Construction/import has no cloud side effects.

Only controller.run after explicit validation/authorization invokes these methods.
Existing SDK credentials are consumed internally by Modal; never inspected here.
"""
from __future__ import annotations

import asyncio
import json
import os
from pathlib import Path
import shutil
import tempfile

from .core import Blocked, atomic_json, sha_file


class ModalBackend:
    def __init__(self):
        self.sb = None
        self.modal = None
        self.before = None

    async def _summary(self):
        from modal.workspace import Workspace
        # Billing has a synchronous API in the installed SDK. Keep it off the
        # event loop; actual settlement remains an explicit post-run unknown.
        def read():
            ws = Workspace.from_context().hydrate()
            summary = ws.billing.summary()
            return {"metered": str(summary.metered_cost), "billed": str(summary.billed_cost)}
        return await asyncio.to_thread(read)

    async def prepare(self, key, plan, output_directory):
        import modal
        self.modal = modal
        self.receipt, self.key = plan["runtime_receipt"], key
        self.before = await self._summary()
        # Missing prepared objects fail before GPU creation. Never create a
        # replacement model volume, build environment, or deployment here.
        self.app = await modal.App.lookup.aio(self.receipt["app_name"], create_if_missing=False)
        self.models = modal.Volume.from_name(self.receipt["model_volume"], create_if_missing=False)
        self.outputs = modal.Volume.from_name(self.receipt["output_volume"], create_if_missing=False)
        await self.models.hydrate.aio()
        await self.outputs.hydrate.aio()
        # Phase A must import the immutable registry image first. from_registry
        # here would defer image preparation into the generation create call.
        self.image = modal.Image.from_id(self.receipt["modal_image_id"])
        await self.image.hydrate.aio()
        # Stable snapshots eliminate local input mutation during upload.
        with tempfile.TemporaryDirectory(prefix="longcat-input-") as temporary:
            temp = Path(temporary)
            remote_assets = []
            for asset in plan["assets"]:
                name = "character.png" if asset["role"] == "image" else "speech.wav"
                dest = temp / name
                shutil.copyfile(asset["path"], dest)
                if sha_file(dest) != asset["sha256"]:
                    raise Blocked("ASSET_CHANGED_BEFORE_UPLOAD")
                remote_assets.append({**{k: v for k, v in asset.items() if k != "path"},
                                      "path": "/outputs/" + key + "/inputs/" + name})
            request = {"baseline": plan["baseline"], "operator": plan["operator"],
                       "assets": remote_assets, "delivery": plan["delivery"],
                       "output_dir": "/outputs/" + key, "model_root": "/models/models",
                       "manifest_sha256": plan["models_manifest_sha256"],
                       "command_timeout_s": plan["command_timeout_s"]}
            atomic_json(temp / "request.json", request)
            def upload():
                with self.outputs.batch_upload(force=False) as batch:
                    for name in ["character.png", "speech.wav", "request.json"]:
                        batch.put_file(temp / name, key + "/inputs/" + name)
            await asyncio.to_thread(upload)

    async def create(self, key, plan):
        self.sb = await self.modal.Sandbox.create.aio(
            "sleep", "infinity", app=self.app, image=self.image,
            name="longcat-" + key[:40], tags={"attempt": key},
            gpu="H200", cpu=(4, 4), memory=(262144, 262144),
            timeout=plan["server_timeout_s"], region=None,
            volumes={"/models": self.models, "/outputs": self.outputs},
            block_network=True, secrets=[],
        )

    def identity(self, key):
        return {"app_name": self.receipt["app_name"], "sandbox_name": "longcat-" + key[:40],
                "sandbox_id": self.sb.object_id if self.sb is not None else None}

    async def execute(self, key, plan):
        process = await self.sb.exec.aio(
            "timeout", "--signal=TERM", "--kill-after=5s", str(plan["command_timeout_s"]),
            "python3", "/opt/step3c4/runtime/execute.py",
            "--request", "/outputs/" + key + "/inputs/request.json",
            timeout=plan["command_timeout_s"] + 5,
        )
        return await process.wait.aio()

    async def _resolve(self, key):
        if self.sb is None:
            self.sb = await self.modal.Sandbox.from_name.aio(self.receipt["app_name"], "longcat-" + key[:40])
        return self.sb

    async def terminate(self, key):
        sb = await self._resolve(key)
        await sb.terminate.aio(wait=True)

    async def status(self, key):
        try:
            sb = await self._resolve(key)
            return "RUNNING" if await sb.poll.aio() is None else "TERMINATED"
        except self.modal.exception.NotFoundError:
            return "NOT_FOUND"  # never infer termination from a missing handle

    async def retrieve(self, key, directory):
        # Remote runtime writes checksummed output metadata only after encoding,
        # technical validation and Volume commit. No directory enumeration of
        # unrelated production data or raw remote logs.
        data = bytearray()
        async for block in self.outputs.read_file.aio(key + "/outputs.json"):
            data.extend(block)
            if len(data) > 65536:
                raise Blocked("OUTPUT_RECEIPT_TOO_LARGE")
        receipt = json.loads(data)
        if receipt.get("technical") != "PASS" or receipt.get("approval") != "UNREVIEWED":
            raise Blocked("OUTPUT_TECHNICAL_VALIDATION_FAILED")
        expected_names = {"native.mp4", "delivery.mp4"}
        if len(receipt.get("files", [])) != 2 or {f.get("name") for f in receipt.get("files", [])} != expected_names:
            raise Blocked("UNEXPECTED_OUTPUT_FILES")
        for f in receipt["files"]:
            if not isinstance(f.get("bytes"), int) or not 0 < f["bytes"] <= 1024**3:
                raise Blocked("OUTPUT_SIZE_INVALID")
            path = directory / f["name"]
            partial = path.with_suffix(path.suffix + ".partial")
            with partial.open("xb") as stream:
                count = 0
                async for block in self.outputs.read_file.aio(key + "/" + f["name"]):
                    count += len(block)
                    if count > f["bytes"]:
                        raise Blocked("OUTPUT_TOO_LARGE")
                    stream.write(block)
            if count != f["bytes"] or sha_file(partial) != f["sha256"]:
                raise Blocked("OUTPUT_CHECKSUM_MISMATCH")
            if path.exists():
                raise Blocked("OUTPUT_OVERWRITE_REJECTED")
            os.replace(partial, path)
        atomic_json(directory / "outputs.json", receipt)

    async def billing(self, key):
        after = await self._summary()
        self.billing_evidence = {"scope": "workspace", "settled": False,
                                 "before": self.before, "after": after,
                                 "attempt_cost": "UNKNOWN"}
        return self.billing_evidence
