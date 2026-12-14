#!/usr/bin/env bash
# Installs requirements.txt without letting pip replace the image's ROCm torch build.
set -euo pipefail

constraints=$(mktemp)
pip freeze | grep -iE '^(torch|torchaudio|torchvision|triton)==' > "$constraints"

# The image uses Ubuntu's system Python, which blocks pip installs by default.
pip install --break-system-packages -c "$constraints" -r requirements.txt
rm -f "$constraints"

python3 -c "import torch; assert torch.version.hip, 'torch is not the ROCm build'; print('torch', torch.__version__, '| GPU:', torch.cuda.get_device_name(0))"
