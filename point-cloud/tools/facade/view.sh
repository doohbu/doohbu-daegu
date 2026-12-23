#!/bin/bash
# 사용: view.sh <동_벽> <그림> : 입힌 벽 (분홍 = 빈 곳) 을 줄여 본다
~/apt-recon/venv/bin/python -I -c "
import cv2,sys
a=cv2.imread('$1.png',-1); b=a[...,:3].copy(); b[a[...,3]==0]=(255,0,255); k=min(1500/b.shape[1],1400/b.shape[0]); cv2.imwrite('$2',cv2.resize(b,None,fx=k,fy=k,interpolation=cv2.INTER_AREA),[1,90])"
