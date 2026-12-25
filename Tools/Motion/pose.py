import os,sys,cv2,numpy as np,mediapipe as mp
from mediapipe.tasks.python import vision,BaseOptions
for n in sys.argv[1:]:
    L=vision.PoseLandmarker.create_from_options(vision.PoseLandmarkerOptions(base_options=BaseOptions(model_asset_path=os.environ.get('POSE_MODEL','pose_landmarker_heavy.task')),running_mode=vision.RunningMode.VIDEO,num_poses=1))
    c=cv2.VideoCapture(n+'.mp4');fps=c.get(5);W=[];I=[];V=[];k=0
    while 1:
        ok,f=c.read()
        if not ok:break
        r=L.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB,data=cv2.cvtColor(f,cv2.COLOR_BGR2RGB)),int(k*1000/fps));k+=1
        if r.pose_world_landmarks:
            W.append([[p.x,p.y,p.z] for p in r.pose_world_landmarks[0]]);I.append([[p.x*f.shape[1],p.y*f.shape[0],p.z*f.shape[1]] for p in r.pose_landmarks[0]]);V.append([p.visibility for p in r.pose_landmarks[0]])
        else:W.append(np.full((33,3),np.nan));I.append(np.full((33,3),np.nan));V.append(np.zeros(33))
    W,I,V=map(np.array,(W,I,V));np.savez(n+'.npz',world=W,image=I,vis=V,fps=fps)
    seg=lambda a,b:np.linalg.norm(W[:,a]-W[:,b],axis=1)
    print(n,'frames',k,'fps',fps,'found',int((~np.isnan(W[:,0,0])).sum()),'visibility',V[:,[11,12,13,14,15,16,23,24,25,26,27,28,31,32]].mean(0).round(2))
    for q,a,b in(('thigh L',23,25),('thigh R',24,26),('shin L',25,27),('shin R',26,28),('upper arm L',11,13),('upper arm R',12,14),('forearm L',13,15),('forearm R',14,16)):print('  %-12s %.3f m +- %.0f%%'%(q,np.nanmean(seg(a,b)),100*np.nanstd(seg(a,b))/np.nanmean(seg(a,b))))
