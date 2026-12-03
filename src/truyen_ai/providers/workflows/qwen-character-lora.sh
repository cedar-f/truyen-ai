#!/usr/bin/env bash
set -euo pipefail

steps=$1
shared=${2:-"$PWD/resources"}
export PYTHONUNBUFFERED=1 HF_HUB_DISABLE_TELEMETRY=1 PIP_DISABLE_PIP_VERSION_CHECK=1
export TOKENIZERS_PARALLELISM=false

phase() {
    printf '%s\n' "$1" >phase.tmp
    mv phase.tmp phase
}

download() {
    local url=$1 file=$2 sha=$3
    if [ -s "$file" ]; then
        return
    fi
    curl -fLsS --retry 2 --connect-timeout 20 "$url" -o "$file.part"
    printf '%s  %s\n' "$sha" "$file.part" | sha256sum --check --status
    mv "$file.part" "$file"
}

phase setup
if ! supervisorctl stop comfyui; then
    supervisorctl status comfyui | grep -Eq 'comfyui[[:space:]]+(STOPPED|EXITED|FATAL)'
fi
models="$shared/models"
mkdir -p "$models" cache output
qwen_edit=https://huggingface.co/Comfy-Org/Qwen-Image-Edit/resolve/f68ace85e60b4a02a323e394253731947657b7d2/split_files
qwen_shared=https://huggingface.co/Comfy-Org/Qwen-Image/resolve/1f12b17be14c89b026c51a91d67c32f84bb047bc/split_files
download "$qwen_edit/diffusion_models/qwen_image_edit_2511_bf16.safetensors" "$models/edit.safetensors" \
    ae42d927b5fac4f278b9a894554c727e619727a63622976f2d95625be4bce08c &
dit_pid=$!
download "$qwen_shared/text_encoders/qwen_2.5_vl_7b.safetensors" "$models/encoder.safetensors" \
    cfafd739459bc86257397259f612a9aee88e5b98e85b5c0d0d1717e898b3463a &
encoder_pid=$!
download "$qwen_shared/vae/qwen_image_vae.safetensors" "$models/vae.safetensors" \
    a70580f0213e67967ee9c95f05bb400e8fb08307e017a924bf3441223e023d1f &
vae_pid=$!

python="$shared/env/bin/python"
if [ ! -f "$shared/trainer-installed" ]; then
    /venv/main/bin/python -m venv --system-site-packages "$shared/env"
    torch_version=$("$python" -c 'import torch; assert torch.cuda.is_available() and torch.cuda.is_bf16_supported(); print(torch.__version__)')
    printf 'torch==%s\n' "$torch_version" >constraints.txt
    "$python" -m pip install --no-cache-dir -c constraints.txt \
        'musubi-tuner @ https://codeload.github.com/kohya-ss/musubi-tuner/tar.gz/f8a1b03794a49239a3539015075f5123d6c07d66'
    touch "$shared/trainer-installed"
fi
wait "$dit_pid"
wait "$encoder_pid"
wait "$vae_pid"

phase cache
"$python" -m musubi_tuner.qwen_image_cache_latents --model_version edit-2511 --dataset_config dataset.toml \
    --vae "$models/vae.safetensors"
"$python" -m musubi_tuner.qwen_image_cache_text_encoder_outputs --model_version edit-2511 --dataset_config dataset.toml \
    --text_encoder "$models/encoder.safetensors"

memory_mib=$("$python" -c 'import torch; print(torch.cuda.get_device_properties(0).total_memory // 1024**2)')
offload=()
if (( memory_mib < 65000 )); then
    offload=(--blocks_to_swap 20)
fi
phase train
start=$(date +%s)
"$python" -m accelerate.commands.launch --num_processes 1 --num_cpu_threads_per_process 2 --mixed_precision bf16 \
    --module musubi_tuner.qwen_image_train_network --model_version edit-2511 --dataset_config dataset.toml \
    --dit "$models/edit.safetensors" --vae "$models/vae.safetensors" --text_encoder "$models/encoder.safetensors" \
    --sdpa --mixed_precision bf16 --fp8_base --fp8_scaled "${offload[@]}" \
    --gradient_checkpointing --optimizer_type adamw8bit --learning_rate 5e-5 --max_data_loader_n_workers 2 \
    --timestep_sampling shift --weighting_scheme none --discrete_flow_shift 2.2 \
    --network_module networks.lora_qwen_image --network_dim 16 --network_alpha 16 --seed 42 \
    --max_train_steps "$steps" --output_dir output --output_name studio-final
printf '%s\n' "$(( $(date +%s) - start ))" >training-seconds

artifact=output/studio-final.safetensors
test -s "$artifact"
sha256sum "$artifact" | cut -d ' ' -f1 >"$artifact.ready.tmp"
mv "$artifact.ready.tmp" "$artifact.ready"
phase done
