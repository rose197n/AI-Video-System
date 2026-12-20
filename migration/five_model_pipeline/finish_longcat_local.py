"""Local, full-frame LongCat finishing. Source and voice are immutable."""
from pathlib import Path
import av, numpy as np, cv2 as cv, imageio_ffmpeg, subprocess as sp, json,hashlib,sys
from scipy.ndimage import gaussian_filter1d as smooth
cv.setNumThreads(3)
base=Path('operator-input/fitness-001-first-video')
src=base/'native.mp4'
wav=base/'speech-15s.wav'
work=base/'visual-review'
output=base/'fitness-001-full-longcat.mp4'
ff=imageio_ffmpeg.get_ffmpeg_exe()
def digest(p):
    with p.open('rb') as stream:return hashlib.file_digest(stream,'sha256').hexdigest()
assert digest(src)==json.loads((base/'receipt.json').read_text())['native']['sha256']
assert digest(wav)==json.loads((base/'video-job.json').read_text())['inputs']['speech']['sha256']
def video():
    with av.open(str(src)) as c:
        c.streams.video[0].thread_type='AUTO'
        for i,f in enumerate(c.decode(video=0)):yield i,f.to_ndarray(format='bgr24')
def save(name,im):cv.imwrite(str(work/(name+'.jpg')),im,[cv.IMWRITE_JPEG_QUALITY,96])
def pack(arr,n):return np.vstack([np.hstack(arr[k:k+n]) for k in range(0,len(arr),n)])
def ramp(x):
    x=np.clip(x,0,1)
    return x*x*(3-2*x)
def mix(a,b,w):
    return np.clip(a.astype('f')+(b.astype('f')-a)*w[...,None],0,255).round().astype(np.uint8)
eyes = np.load(base/'corrections/dwpose.npy')[:,0,60:72,:2]*[736,1248]
def crop_eye(im,i):
    a,b=eyes[i,:6].mean(0),eyes[i,6:].mean(0)
    w,h=(b-a)/104.
    F=np.array([[w,-h,a[0]-w*56+h*43],[h,w,a[1]-h*56-w*43]])
    return cv.warpAffine(im,F,(216,86),flags=cv.INTER_CUBIC|cv.WARP_INVERSE_MAP),F
def measure(im):
    # Separate the redder lip ridge from the skin, teeth and dark aperture.
    x0,y0=314,272
    cut=im[y0:441,x0:539]
    b,g,r=cv.split(cut.astype(np.float32))
    lab=cv.cvtColor(cut, cv.COLOR_BGR2LAB).astype(np.float32)
    a=lab[:,:,1]-128
    warm=lab[:,:,2]-128
    prob=np.clip((a-14)/14,0,1)*np.clip((a-warm-6)/12,0,1)*np.clip((r-60)/50,0,1)
    prob=cv.GaussianBlur(prob, (5,5),0)
    maxes=cv.boxFilter(prob,-1,(90,58))
    _,_,_,(cx,cy)=cv.minMaxLoc(maxes)
    yy,xx=np.indices(prob.shape)
    win=(abs(xx-cx)<58)&(abs(yy-cy)<41)
    prob*=win
    ww=prob**1.1
    m=ww.sum()+1.e-6
    u=(xx*ww).sum()/m;v=(yy*ww).sum()/m
    sx=np.sqrt(((xx-u)**2*ww).sum()/m)
    angle=np.clip(((xx-u)*(yy-v)*ww).sum()/m/max(11**2,sx**2),-.55,.4)
    # An opening is a contiguous gap between the lip ridges near the horizontal center.
    def get(px):
        y=np.arange(-42,43,dtype=np.float32)
        x=np.arange(-12,13,dtype=np.float32)
        X,Y=np.meshgrid(x,y)
        return cv.remap(px,(X+u).astype(np.float32),(v+Y+X*angle).astype(np.float32),cv.INTER_LINEAR)
    zz=get(prob)
    Z=get(cut)
    return np.array([u+x0,v+y0,angle,sx,m]),zz,Z,prob

def opening(frame):
    a,z,c,_=measure(frame)
    b,g,r=cv.split(c.astype('f'))
    inside=np.maximum(ramp((47-(r-g))/24)*ramp((b-g+25)/14),ramp((107-r)/41))
    prob=smooth(inside[:,3:-3].mean(axis=1),1.1)
    pos=np.arange(-42,43)
    low=pos[(prob>.39)&(pos>=-34)&(pos<=6)]
    if not len(low):return [*a[:4],a[1]-8,0]
    groups=np.split(low,np.flatnonzero(np.diff(low)>3)+1)
    active=max(groups,key=lambda s:len(s)-abs(s.mean()+10)*.13)
    top,btm=active[0],active[-1]
    if btm< -20 or top>1 or top== -34 and btm<=-23:return [*a[:4],a[1]-8,0]
    return [*a[:4],a[1]+(top+btm)*.5,btm-top+1]

def mouth(im,track):
    x,y,slope,sx,cy,h=track
    take=min(13.5,max(0,(h-3)*.46))
    if take<.24:return
    l,t=round(x)-93,round(cy)-56
    patch=im[t:t+158,l:l+186]
    Y,X=np.indices(patch.shape[:2],dtype='f')
    dx=X+l-x
    dy=Y+t-cy-slope*dx
    width=np.clip(3.8*sx,53,78)
    spread=ramp((width-abs(dx))/(width*.72))
    q=ramp((dy+0.52*h)/max(h-take*.65,6))
    dist=take*(q-.22)*spread*ramp((dy+44)/27)*ramp((96-dy)/60)
    patch[:]=cv.remap(patch,(X-slope*dist*.55).astype('f'),(Y+dist).astype('f'),cv.INTER_CUBIC,borderMode=cv.BORDER_REPLICATE)

def grey(a):return cv.cvtColor(a,cv.COLOR_BGR2GRAY)
def reg(a,b,mask):
    # stationary equipment, robust translation/rotation despite occlusions
    p0=cv.goodFeaturesToTrack(grey(a),140,.007,6,mask=mask)
    p1,st,err=cv.calcOpticalFlowPyrLK(grey(a),grey(b),p0,None,winSize=(19,19),maxLevel=2)
    use=(st.ravel()==1)&(err.ravel()<30)
    m,ins=cv.estimateAffinePartial2D(p0[use],p1[use],method=cv.RANSAC,ransacReprojThreshold=2.5)
    if m is None or np.linalg.norm(m[:,2])>35 or abs(m[0,0]-1)>.05 or abs(m[1,0])>.05:
        return np.array([[1,0,0],[0,1,0]],dtype='f')
    return m.astype('f')

def warp(im,m):
    return cv.warpAffine(im,m,im.shape[1::-1],flags=cv.INTER_LINEAR,borderMode=cv.BORDER_REFLECT_101)

def headset_edges(srcs):
    # Track the outline of the headphones to keep passing figures behind the subject.
    ref=grey(srcs[0])
    anchors=np.float32([[281,0],[253,35],[237,62],[221,100],[215,133],[216,157],[212,181],[201,210],[191,245],[184,272],[176,307],[166,340]])
    inner=np.float32([[249,83],[260,71],[272,52],[244,124],[228,145],[239,164],[247,188],[255,206],[236,229],[269,227],[241,208],[283,193],[233,114],[239,154],[269,139]])
    track=[]
    for f in srcs:
        to,st,er=cv.calcOpticalFlowPyrLK(ref,grey(f),inner,None,winSize=(27,27),maxLevel=2)
        use=(st.ravel()==1)&(er.ravel()<31)
        m=None
        if use.sum()>=4:
            m,_=cv.estimateAffinePartial2D(inner[use],to[use],method=cv.RANSAC,ransacReprojThreshold=4)
        if m is None or abs(m[0,0]-1)>.16 or abs(m[1,0])>.28:
            track.append(track[-1].copy());continue
        arr=anchors@m[:,:2].T+m[:,2]
        track.append(np.interp(np.arange(340),arr[:,1],arr[:,0]))
    from scipy.ndimage import median_filter
    return smooth(median_filter(np.array(track),size=(3,1)),.72,axis=0).astype('f')

def background(srcs,left):
    H,W=srcs[0].shape[:2]
    y,x=np.indices((H,W),dtype='f')
    if left:
        static=(x<73)|((y>190)&(x<171))|(y<35)
        edges=headset_edges(srcs)
        mask=ramp((322-y)/50)
    else:
        static=(y>268)|((x<95)&(x>44))|((y<36)&(x>100))
        mask=ramp((x-93+.19*y)/17)*ramp((333-y)/51)
    ref=srcs[65]
    mat=smooth(np.array([reg(ref,f,(static*255).astype('uint8')) for f in srcs]),1.,axis=0)
    stabilized=[warp(f,cv.invertAffineTransform(m)) for f,m in zip(srcs,mat)]
    # Preserve a single continuous passage on the treadmill and one exercise on the left.
    def composite(patch,i):
        if left:
            at=np.interp(i,[0,75,210,374],[0,36,73,106])
        else:
            at=np.interp(i,[0,57,374],[0,52,87])
        j=int(at)
        plate=cv.addWeighted(stabilized[j],1-(at-j),stabilized[j+1],at-j,0)
        plate=warp(plate,mat[i])
        # Very mild lens defocus separates distant background from hair and headphones.
        plate=cv.GaussianBlur(plate,(0,0),2.05 if left else 2.1)
        w=mask.copy()
        if left:
            edge=edges[i,:,None]
            w*=ramp((edge-x+1)/6)
            donor=edges[j,:,None]
            delta=mat[i]-mat[j]
            donor=donor+delta[0,0]*donor+delta[0,1]*y+delta[0,2]
            shift=np.clip(edge-donor+4,0,45)
            plate=cv.remap(plate,x-shift*ramp((x-edge+63)/61),y,cv.INTER_LINEAR,borderMode=cv.BORDER_REPLICATE)
            # Keep fine hair below the padded earcup.
            hair=(patch[:,:,2].astype('f')-patch[:,:,0]>10)&(patch[:,:,1]<94)&(x>edge-20)&(y>203)
            w*=1-cv.GaussianBlur(hair.astype('f'),(0,0),1.3)
        patch[:]=mix(patch,plate,w)
    return composite

def align_eyes(samples):
    offsets=[]; fixed={}
    # Map each glance to a nearby lens-facing look from this same take.
    for begin,end,donor in ((98,116,82),(161,179,145)):
        offsets=[]
        for i in range(begin,end):
            s=samples[donor+i-begin][0]
            d=samples[i][0]
            # Register on the orbital contours, never on the moving pupils.
            mask=np.full((86,216),255,np.uint8)
            for c in [56,160]:cv.ellipse(mask,(c,43),(31,12),0,0,360,0,-1)
            m=np.eye(2,3,dtype='f')
            try:
                _,m=cv.findTransformECC(grey(s),grey(d),m,cv.MOTION_AFFINE,
                      (cv.TERM_CRITERIA_EPS|cv.TERM_CRITERIA_COUNT,24,1.e-4),mask,5)
            except cv.error:pass
            if np.abs(m[:,:2]-np.eye(2)).max()>.12 or np.max(abs(m[:,2]))>14:m=np.eye(2,3,dtype='f')
            offsets.append(m)
        for i,m in enumerate(smooth(np.array(offsets),1.15,axis=0),begin):
            fixed[i]=(donor+i-begin,m)
    return fixed

def gaze(im,i,fixed,samples):
    if i not in fixed:return
    j,m=fixed[i]
    d,F=samples[i]
    s=samples[j][0]
    yy,xx=np.indices(d.shape[:2],dtype='f')
    mask=0
    for x in (56,160):
        mask=mask+ramp((1-((xx-x)/44)**2-((yy-42)/23)**2)/.62)
    # Use one resampling pass in the original frame coordinates.
    m2=F@np.vstack((m,[0,0,1]))
    M=m2@np.vstack((cv.invertAffineTransform(samples[j][1]),[0,0,1]))
    x0,y0=np.int32(F[:,2])-[28,36]
    for mat in (M,m2):mat[:,2]-=[x0,y0]
    part=im[y0:y0+159,x0:x0+278]
    dims=part.shape[1::-1]
    alpha=cv.warpAffine(mask,m2,dims)
    source=cv.warpAffine(raweyes[j],M,dims,flags=cv.INTER_CUBIC)
    # Match the broad lighting across the skin at the seams.
    delta=cv.GaussianBlur(part.astype('f')-source.astype('f'),(0,0),11)
    adjusted=np.clip(source+np.clip(delta,-20,20)*.65,0,255)
    part[:]=mix(part,adjusted,alpha)

lefts=[];rights=[]; lips=[]; es=[];raweyes={}
for i,frame in video():
    es.append(crop_eye(frame,i))
    lefts.append(frame[:340,:320].copy());rights.append(frame[:358,-250:].copy())
    if i<180:raweyes[i]=frame[:400].copy()
    lips.append(opening(frame))
assert len(lips)==375
track=np.array(lips)
heights=track[:,-1].copy()
track[:,-1]=smooth(heights,.69)
track[:,4]=smooth(track[:,4],.38)
print('opening estimates',np.percentile(heights,[0,50,75,90,95,100]),'changes',(track[:,-1]>4).sum(),flush=True)
leftbg=background(lefts,True);rightbg=background(rights,False)
fixed=align_eyes(es)
def edit(im,i):
    mouth(im,track[i])
    gaze(im,i,fixed,es)
    leftbg(im[:340,:320],i)
    rightbg(im[:358,-250:],i)
if '--preview' in sys.argv:
    results=[]; overview=[]; checks=[]; before=[]
    for i,frame in video():
        if i not in fixed and i%10!=0 and i not in [18,19,27,31,42,58,94,106,112,117,137,183,187,232,254,300,307,374,heights.argmax()]:continue
        original=frame.copy()
        edit(frame,i)
        if i in fixed:
            thumb=crop_eye(frame,i)[0]
            cv.putText(thumb,str(i),(2,80),0,.48,(255,255,255))
            checks.append(thumb)
        if i in [0,18,19,27,31,42,58,94,106,112,117,137,183,187,232,254,300,307,374]:
            results.append(np.vstack([a[285:435,339:526] for a in (original,frame)]))
        if i in [106,170,187,307]:
            save('qc'+str(i),frame[:550])
        if i%10==0:
            overview.append(cv.resize(np.hstack((frame[:320,:232],frame[:320,-182:])),(264,204)))
    results.append(results[-1])
    save('compare-mouth',pack(results,5))
    save('compare-eyes',pack(checks,6))
    save('compare-bg',pack(overview[:36],6))
    sys.exit(0)
