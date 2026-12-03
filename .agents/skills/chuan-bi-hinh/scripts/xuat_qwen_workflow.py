"""Export the tested Qwen BF16 frame preset as a ComfyUI API graph."""
import argparse
import json
from pathlib import Path


NEGATIVE = (
    "duplicate subjects, copied character sheet, inset portraits, detached limbs, malformed hands, "
    "broken perspective, unintended lettering, watermark, muddy detail"
)


def graph_for(layout, references, prompt, negative, seed, denoise, flip_layout=False):
    graph = {}

    def node(kind, **inputs):
        key = str(len(graph) + 1)
        graph[key] = {"class_type": kind, "inputs": inputs}
        return [key, 0]

    unet = node("UNETLoader", unet_name="qwen_image_edit_2511_bf16.safetensors", weight_dtype="default")
    flow = node("ModelSamplingAuraFlow", model=unet, shift=3.1)
    model = node("CFGNorm", model=flow, strength=1.0)
    clip = node("CLIPLoader", clip_name="qwen_2.5_vl_7b.safetensors", type="qwen_image", device="default")
    vae = node("VAELoader", vae_name="qwen_image_vae.safetensors")
    base = node("LoadImage", image=layout)
    if flip_layout:
        base = node("ImageFlip", image=base, flip_method="y-axis: horizontally")
    main = node("ImageScale", image=base, upscale_method="lanczos", width=1792, height=1008, crop="center")
    images = {"image1": main}
    for index, filename in enumerate(references, 2):
        images[f"image{index}"] = node("LoadImage", image=filename)

    def conditioning(text):
        encoded = node("TextEncodeQwenImageEditPlus", clip=clip, vae=vae, prompt=text, **images)
        return node("FluxKontextMultiReferenceLatentMethod", conditioning=encoded,
                    reference_latents_method="index_timestep_zero")

    positive_condition = conditioning(prompt)
    negative_condition = conditioning(negative)
    latent = node("VAEEncode", pixels=main, vae=vae)
    output = node("KSampler", model=model, positive=positive_condition, negative=negative_condition, latent_image=latent,
                  seed=seed, steps=40, cfg=4.0, sampler_name="euler", scheduler="simple", denoise=denoise)
    decoded = node("VAEDecode", samples=output, vae=vae)
    node("SaveImage", images=decoded, filename_prefix="studio-qwen/frame")
    return graph


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--layout", required=True, type=Path, help="Staged composition or approved panel")
    parser.add_argument("--reference", action="append", default=[], type=Path,
                        help="Shared scene plate or single-view character reference, up to two")
    parser.add_argument("--prompt", required=True, type=Path, help="UTF-8 shot prompt")
    parser.add_argument("--negative-prompt", type=Path, help="Optional UTF-8 negative prompt")
    parser.add_argument("--out", required=True, type=Path, help="Graph JSON to write")
    parser.add_argument("--denoise", type=float, default=.70)
    parser.add_argument("--seed", type=int, default=17000)
    parser.add_argument("--flip-layout", action="store_true")
    options = parser.parse_args()

    if len(options.reference) > 2:
        parser.error("Use one layout and at most two supplementary images.")
    if not 0 < options.denoise <= 1 or not 0 <= options.seed < 2**64:
        parser.error("Choose a denoise value in (0, 1] and an unsigned 64-bit seed.")
    images = [options.layout, *options.reference]
    paths = [*images, options.prompt]
    if options.negative_prompt:
        paths.append(options.negative_prompt)
    for path in paths:
        if not path.is_file():
            parser.error(f"Input file is missing: {path}")
    names = [source.name for source in images]
    if len(set(names)) != len(names):
        parser.error("Image basenames must be distinct in the ComfyUI input directory.")
    if options.out.suffix.casefold() != ".json" or options.out.resolve() in {path.resolve() for path in paths}:
        parser.error("Choose a separate JSON output path.")
    prompt = options.prompt.read_text(encoding="utf-8-sig").strip()
    if not prompt:
        parser.error("The shot prompt is empty.")
    negative = options.negative_prompt.read_text(encoding="utf-8-sig").strip() if options.negative_prompt else NEGATIVE
    result = graph_for(names[0], names[1:], prompt, negative, options.seed, options.denoise, options.flip_layout)
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(options.out.resolve())


if __name__ == "__main__":
    main()
