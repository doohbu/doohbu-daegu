import cv2,numpy as np,sys
for f in sys.argv[1:]:
    a=cv2.imread(f,-1); g=cv2.cvtColor(a[...,:3],cv2.COLOR_BGR2GRAY).astype(np.float32); r=np.abs(np.diff(g,axis=0))[int(2/.02):int(34/.02)].mean(1); r-=r.mean(); c=np.correlate(r,r,'full')[len(r)-1:]; k=np.arange(120,150); p=k[c[k].argmax()]; k5=np.arange(p*5-30,p*5+30); print(f.split('/')[-1],'층 간격',round(k5[c[k5].argmax()]*.02/5,3))
