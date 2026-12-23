#!/bin/bash
# Colab VM 에서 TRELLIS.2 환경 (v2): CUDA 12.4 · gcc 12 를 고정 (v1 은 conda-forge nvcc 13.5 · gcc 15 가 잡혀 torch cu124 와 안 맞아 확장 빌드가 모두 실패).
# 사용: bash trellis_setup_v2.sh [env 이름] [--test-only]   기록: /content/setup_v2.log
set -x
ENV=${1:-trellis2}; cd /content
[ -x bin/micromamba ] || curl -Ls https://micro.mamba.pm/api/micromamba/linux-64/latest | tar -xj bin/micromamba
export MAMBA_ROOT_PREFIX=/content/mamba
./bin/micromamba create -y -n $ENV --strict-channel-priority -c nvidia/label/cuda-12.4.1 -c conda-forge \
  python=3.10 "cuda-nvcc=12.4.*" "cuda-cudart-dev=12.4.*" "cuda-libraries-dev=12.4.*" "gcc_linux-64=12.*" "gxx_linux-64=12.*" ninja git || exit 1
eval "$(./bin/micromamba shell hook -s bash)"; micromamba activate $ENV
export CUDA_HOME=$CONDA_PREFIX
export CPATH=$CONDA_PREFIX/targets/x86_64-linux/include:$CPATH
export LIBRARY_PATH=$CONDA_PREFIX/targets/x86_64-linux/lib:$CONDA_PREFIX/lib:$LIBRARY_PATH
export CC=$(ls $CONDA_PREFIX/bin/x86_64-conda-linux-gnu-gcc) CXX=$(ls $CONDA_PREFIX/bin/x86_64-conda-linux-gnu-g++)
export TORCH_CUDA_ARCH_LIST="8.9" MAX_JOBS=8
nvcc --version | tail -1; $CC --version | head -1
pip install -q torch==2.6.0 torchvision==0.21.0 --index-url https://download.pytorch.org/whl/cu124 || exit 2
ABI=$(python -c "import torch;print('TRUE' if torch._C._GLIBCXX_USE_CXX11_ABI else 'FALSE')")
pip install -q "https://github.com/Dao-AILab/flash-attention/releases/download/v2.7.3/flash_attn-2.7.3+cu12torch2.6cxx11abi${ABI}-cp310-cp310-linux_x86_64.whl" || echo "flash-attn 휠 실패"
if [ "$2" = "--test-only" ]; then
  [ -d /tmp/extensions/nvdiffrast ] || git clone -b v0.4.0 https://github.com/NVlabs/nvdiffrast.git /tmp/extensions/nvdiffrast
  pip install /tmp/extensions/nvdiffrast --no-build-isolation -v > /content/nvd_v2.log 2>&1 && echo NVDIFFRAST_OK || echo NVDIFFRAST_FAIL
  exit 0
fi
[ -d TRELLIS.2 ] || git clone -b main https://github.com/microsoft/TRELLIS.2.git --recursive || exit 3
cd TRELLIS.2
. ./setup.sh --basic --nvdiffrast --nvdiffrec --cumesh --o-voxel --flexgemm
python -c "import torch, flash_attn, nvdiffrast, o_voxel, cumesh, flex_gemm; print('OK', torch.__version__, torch.cuda.get_device_name(0))" && echo SETUP_DONE || echo SETUP_FAIL
