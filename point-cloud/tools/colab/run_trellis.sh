#!/bin/bash
export MAMBA_ROOT_PREFIX=/content/mamba
eval "$(/content/bin/micromamba shell hook -s bash)"; micromamba activate t2b
export CUDA_HOME=$CONDA_PREFIX CPATH=$CONDA_PREFIX/targets/x86_64-linux/include LIBRARY_PATH=$CONDA_PREFIX/targets/x86_64-linux/lib:$CONDA_PREFIX/lib
cd /content/TRELLIS.2; export PYTHONPATH=/content/TRELLIS.2:$PYTHONPATH
python /content/run_trellis.py /content/input_120.png /content/out_120.glb
echo RUN_DONE
