#!/bin/bash
# setup_v2 --test-only 로 만든 환경 (t2b: CUDA 12.4 · gcc 12 · torch 2.6 · flash-attn · nvdiffrast) 에 TRELLIS.2 나머지를 깐다. 기록: /content/setup_v2c.log
set -x
ENV=${1:-t2b}; cd /content
export MAMBA_ROOT_PREFIX=/content/mamba
eval "$(./bin/micromamba shell hook -s bash)"; micromamba activate $ENV
export CUDA_HOME=$CONDA_PREFIX
export CPATH=$CONDA_PREFIX/targets/x86_64-linux/include:$CPATH
export LIBRARY_PATH=$CONDA_PREFIX/targets/x86_64-linux/lib:$CONDA_PREFIX/lib:$LIBRARY_PATH
export CC=$(ls $CONDA_PREFIX/bin/x86_64-conda-linux-gnu-gcc) CXX=$(ls $CONDA_PREFIX/bin/x86_64-conda-linux-gnu-g++)
export TORCH_CUDA_ARCH_LIST="8.9" MAX_JOBS=10
[ -d TRELLIS.2 ] || git clone -b main https://github.com/microsoft/TRELLIS.2.git --recursive
cd TRELLIS.2
. ./setup.sh --basic --nvdiffrec --cumesh --o-voxel --flexgemm
python -c "import torch, flash_attn, nvdiffrast, o_voxel, cumesh, flex_gemm; print('OK', torch.__version__, torch.cuda.get_device_name(0))" && echo SETUP_DONE || echo SETUP_FAIL
