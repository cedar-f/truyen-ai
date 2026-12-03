"""ComfyUI node for distinct FLUX.2 prompts and aligned references in one latent batch."""
import torch


def stack(tensors, field):
    shapes = [tuple(tensor.shape) for tensor in tensors]
    if any(shape != shapes[0] for shape in shapes):
        raise ValueError(f"STUDIO_BATCH_SHAPE: {field} {shapes}")
    return torch.cat(tensors, dim=0)


def stack_text(embeddings):
    # Flux2.extra_conds left-pads to at least 512 tokens. Extend that padding
    # to the longest text in this batch without discarding any prompt tokens.
    lengths = [tensor.size(1) for tensor in embeddings]
    target = max(512, *lengths)
    if target - max(512, min(lengths)) > 256:
        raise ValueError(f"STUDIO_BATCH_SHAPE: text lengths too far apart {lengths}")
    aligned = [torch.nn.functional.pad(tensor, (0, 0, target - length, 0))
               for tensor, length in zip(embeddings, lengths)]
    return stack(aligned, "text")


class StudioFluxBatchConditioning:
    @classmethod
    def INPUT_TYPES(cls):
        return {
            "required": {"first": ("CONDITIONING",)},
            "optional": {f"item_{index}": ("CONDITIONING",) for index in range(2, 9)},
        }

    RETURN_TYPES = ("CONDITIONING",)
    FUNCTION = "combine"
    CATEGORY = "Truyen AI Studio"

    def combine(self, first, **items):
        conditions = [first, *(items[key] for key in sorted(items))]
        if any(len(condition) != 1 or not isinstance(condition[0][1], dict) for condition in conditions):
            raise ValueError("STUDIO_BATCH_SHAPE: expected one conditioning row per image")
        embeddings, metadata = zip(*(condition[0] for condition in conditions))
        # Flux consumes attention_mask only alongside attention_mask_img_shape.
        # The Klein text encoder already used its own token mask for the encoding.
        metadata = [
            {key: value for key, value in row.items() if key != "attention_mask" or "attention_mask_img_shape" in row}
            for row in metadata
        ]
        if any(set(row) != set(metadata[0]) for row in metadata):
            raise ValueError("STUDIO_BATCH_SHAPE: conditioning keys differ")
        merged = {}
        for key, value in metadata[0].items():
            values = [row[key] for row in metadata]
            if torch.is_tensor(value):
                merged[key] = stack(values, key)
            elif key == "reference_latents":
                if any(len(refs) != len(value) for refs in values):
                    raise ValueError("STUDIO_BATCH_SHAPE: reference counts differ")
                merged[key] = [stack(tensors, f"reference {index}")
                               for index, tensors in enumerate(zip(*values), 1)]
            elif all(other == value for other in values):
                merged[key] = value
            else:
                raise ValueError(f"STUDIO_BATCH_SHAPE: conditioning field {key} differs")
        return ([[stack_text(embeddings), merged]],)


NODE_CLASS_MAPPINGS = {"StudioFluxBatchConditioning": StudioFluxBatchConditioning}
