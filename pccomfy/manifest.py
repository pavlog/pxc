"""The model manifest: which files each tab needs, and where a user gets them.

Pure data, no ComfyUI and no Tk. Three levels per tab (decided with the user, see PLAN.md task 6 to 8):

* ``required``: files the whole tab needs. When one is missing the tab is greyed out.
* ``modes[mode].requires``: extra files of one mode. When one is missing the whole tab is locked (standard settings rule),
  unless the mode is ``alone``: then only that mode is greyed out (every function with a LoRA of its own, 27.12.).
* ``optional`` (tab or mode): switches and helpers (speed LoRAs, prompt enhancers). A missing one is only a note.

The file names are the ones the shipped ``workflows/*.json`` load (checked by tests/test_detection.py). The tab level
``required`` set is mirrored in ``models.Model.requires`` (the same names, ``tab_required``); a test keeps the two equal.
Download links are direct file links (Hugging Face ``resolve/main``, Civitai download API), each checked on 2026-10-27
against the user's working copy by size and, where the name was not unique, by SHA256; the table with licences is
``docs/model-downloads.md``. An empty link means: no public source right now.
The files themselves (name, kind, link, note, size, SHA-256) live in ``models.json`` next to this file, read at start (7.11.); which model needs which file stays here (``TABS``).
"""

from __future__ import annotations

import json
from dataclasses import dataclass, field, replace
from pathlib import Path

from . import kandinsky, variants
from .workflows import CUTOUT_FILES, cutout_nodes

# kind -> (loader node class, input field, folder inside ComfyUI's models folder)
KINDS = {
    "unet": ("UNETLoader", "unet_name", "diffusion_models"),
    "clip": ("CLIPLoader", "clip_name", "text_encoders"),
    "vae": ("VAELoader", "vae_name", "vae"),
    "lora": ("LoraLoaderModelOnly", "lora_name", "loras"),
    "preview": (
        "",
        "",
        "vae_approx",
    ),  # live preview decoders (TAESD): no loader node, ComfyUI lists /models/vae_approx
    "bg_removal": (
        "LoadBackgroundRemovalModel",
        "bg_removal_name",
        "background_removal",
    ),  # "Cut out" in the reference slots
    "upscale_model": ("UpscaleModelLoader", "model_name", "upscale_models"),  # 4x UltraSharp in Flux 3 Upscale
    "checkpoint": ("CheckpointLoaderSimple", "ckpt_name", "checkpoints"),  # SAM 3 for Pick object (25.11.)
}
# helpers several models share, listed apart in the settings window as "Additional models" (user 30.10.), with their use
# Own use line of a file under "Additional" with no model list behind it (the scissors work with every model, so no "...: Flux 3, Flux 2 ..."; user 6.11.)
ADDITIONAL_USE = {
    "birefnet.safetensors": "Cut out window, and Cut out in the reference slots of Multi image edit",  # shown as "(for: ...)", one pair of brackets (user 29.11.)
    "rmbg-2.0.safetensors": "Cut out window",
    "sam3.1_multiplex_fp16.safetensors": "Cut out window, select by click",
    "rmbg3_int8_convrot.safetensors": "Replace Background, Cut out window; needs ComfyUI 0.46",
    # RMBG-3.0's own two files; some models list them too, but the Cut out window points to this page
    "qwen3vl_4b_int8_convrot.safetensors": "RMBG-3.0 in Replace Background and the Cut out window",
    "flux2-vae.safetensors": "RMBG-3.0 in Replace Background and the Cut out window",
}
ADDITIONAL_KINDS = {"bg_removal": "Cut out", "preview": "Live preview", "checkpoint": "Cut out"}
# every file of the Cut out window's tools: the "Additional" page lists them whether or not a model names them
TOOL_FILES = ("sam3.1_multiplex_fp16.safetensors", *CUTOUT_FILES["rmbg3"])
# the Cut out files of that page by model, in the order of the Cut out window's tabs
CUTOUT_GROUPS = (
    ("SAM 3", ("sam3.1_multiplex_fp16.safetensors",)),
    ("BiRefNet", CUTOUT_FILES["birefnet"]),
    ("RMBG-2.0", CUTOUT_FILES["rmbg2"]),
    ("RMBG-3.0", CUTOUT_FILES["rmbg3"]),
)
KIND_LABEL = {
    "unet": "Diffusion model",
    "clip": "Text encoder",
    "vae": "VAE",
    "lora": "LoRA",
    "preview": "Preview decoder",
    "bg_removal": "Background removal",
    "upscale_model": "Upscale model",
    "checkpoint": "Segmentation model",
}  # only SAM 3 is a checkpoint (user 29.11.)


@dataclass(frozen=True)
class File:
    name: str  # as ComfyUI lists it (a LoRA carries its sub-folder, "Moss\\lora_dmd2.safetensors")
    kind: str  # key of KINDS
    url: str = ""  # direct download link ("" = no public source right now)
    note: str = ""  # licence, gated, "likely, not confirmed" ...
    aliases: tuple = ()  # other names the same file is known under
    size: int = 0  # bytes, as the source serves it (0 = not known)
    sha256: str = ""  # the SHA-256 the source publishes ("" = none published); set from _SHA256 below

    @property
    def size_text(self) -> str:
        """ "9.4 GB", "165 MB" ("" when not known)."""
        if not self.size:
            return ""
        if self.size < 1e6:
            return f"{max(1, round(self.size / 1e3))} KB"
        return f"{self.size / 1e9:.1f} GB" if self.size >= 1e9 else f"{self.size / 1e6:.0f} MB"

    @property
    def folder(self) -> str:
        return KINDS[self.kind][2]

    @property
    def target(self) -> str:
        """Where to put it, relative to ComfyUI's models folder (Windows spelling)."""
        sub = self.name.replace("/", "\\").rpartition("\\")[0]
        return "models\\" + self.folder + (("\\" + sub) if sub else "")


MODELS_JSON = Path(__file__).with_name(
    "models.json"
)  # the files and their download links (user 7.11.: a file of its own, easy to change)
_FIELDS = {
    "name",
    "kind",
    "url",
    "note",
    "aliases",
    "size",
    "sha256",
    "comment",
}  # "comment" is for the reader of the file and is ignored


def load_files(path: Path = MODELS_JSON) -> list[File]:
    """The files of ``models.json`` in their order. A broken file stops the start with a message that names the entry."""
    try:
        doc = json.loads(Path(path).read_text(encoding="utf-8"))
        entries = doc["files"]
    except (OSError, ValueError, KeyError, TypeError) as e:
        raise ValueError(f"{path}: cannot read the model list ({e}).") from e
    out: list[File] = []
    for i, e in enumerate(entries):
        where = f"{path}, entry {i + 1} ({e.get('name', '?') if isinstance(e, dict) else '?'})"
        if not isinstance(e, dict) or not isinstance(e.get("name"), str) or not e["name"]:
            raise ValueError(f"{where}: needs a name.")
        if set(e) - _FIELDS:
            raise ValueError(f"{where}: unknown field {sorted(set(e) - _FIELDS)}.")
        if e.get("kind") not in KINDS:
            raise ValueError(f"{where}: kind must be one of {', '.join(KINDS)}.")
        if not isinstance(e.get("size", 0), int) or isinstance(e.get("size", 0), bool):
            raise ValueError(f"{where}: size must be a whole number of bytes.")
        if e["name"] == kandinsky.OTHER:
            continue  # the data of both versions stays in models.json; only the standard file is a download (kandinsky.STANDARD)
        out.append(
            File(
                e["name"],
                e["kind"],
                e.get("url", ""),
                e.get("note", ""),
                tuple(e.get("aliases", ())),
                e.get("size", 0),
                e.get("sha256", ""),
            )
        )
    names = [f.name for f in out]
    if len(set(names)) != len(names):
        raise ValueError(f"{path}: a file name appears twice: {sorted({n for n in names if names.count(n) > 1})}.")
    return out


# a known variant of a diffusion model (pccomfy/variants.py, user 20.11.) counts as our file when ours is missing
_LIST = [
    replace(f, aliases=f.aliases + tuple(a for a in variants.aliases_of(f.name) if a not in f.aliases))
    for f in load_files()
]
FILES: dict[str, File] = {f.name: f for f in _LIST}


@dataclass(frozen=True)
class ModeSpec:
    requires: tuple = ()  # extra files this mode needs on top of the tab's
    optional: tuple = ()  # files of switches that belong to this mode
    nodes: tuple = ()  # node classes this mode needs (checked against ComfyUI's /object_info)
    alone: bool = False  # a missing file or node locks only this mode, not the model: every mode with a LoRA of its own
    # (27.12.); the settings window and the README list its files with the additional features
    nodes_lock: bool = (
        False  # with `alone`: a missing node still locks the model (ComfyUI too old for it, or no ComfyUI-KJNodes)
    )


@dataclass(frozen=True)
class TabSpec:
    required: tuple  # files the whole tab needs
    modes: dict = field(default_factory=dict)  # mode key -> ModeSpec (a mode that is not here has no extras)
    optional: tuple = ()  # files of switches that belong to the whole tab


_UPS = "flux2-vae.safetensors"
_IDEO46_LORA = "qwen3vl_8b_ideogram_4.6_magic_prompt_lora_bf16.safetensors"
_IDEO46_RESTORE = "Ideogram\\ID4.6_Up_lora.safetensors"
_IDEO46_OUTPAINT = "Ideogram\\ideogram-4.6-dev-outpaint.safetensors"
_MOSS_ULTRA = "Moss\\lenovo_moss.safetensors"
_QWEN_LIGHT = "qwen\\Qwenimag21_c2-st2000.safetensors"
_FLUX2_HARMONIZE = "Flux 2\\flux2_klein_rmsharmonize.safetensors"
_ULTRA = ("Flux 2\\ultra_real_v4.safetensors",)
_UPSAMPLER = "qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors"
_TAEF2 = "taef2_decoder.pth"  # live preview of the Flux 2 latent: Flux 2, Flux 3, Fibo, MOSS
_TAESDXL = "taesdxl_decoder.pth"  # live preview of the SDXL latent (user 3.12.)
DESCRIBE_FALLBACK = (
    "qwen3.5_9b_int8_convrot.safetensors"  # the LLM button and "Describe" in the reference slots (user 30.10.)
)
# Sketch runs never without a writer (sketch round 2: 45 of 72 without, 64 of 71 with); missing, it locks only the tab
# Sketch (user 9.11.). Flux 3 writes with BFL's upsampler, Qwen with its own qwen3.5 9B w4a8 (16.11. evening), Flux 2 with qwen3vl 4B and an instruction prompt (writer
# round 10.11., option B). Fibo's Sketch is its edit graph without a writer: no files of its own.
_SKETCH = ModeSpec(requires=(_UPSAMPLER,), alone=True)
# Vary Image: the text model that describes the picture, a file the model already uses for something else (its encoder or
# its prompt writer): no extra download. Z-Image has no such file, for it the best writer is an optional one. The values of Mode.vary were rated with the texts of exactly this file.
_WRITER_4B = "qwen3vl_4b_int8_convrot.safetensors"
_WRITER_8B = "qwen3vl_8b_int8_convrot.safetensors"
VARY_WRITERS = {
    "flux3": _WRITER_4B,
    "flux2": _WRITER_4B,
    "qwen": _WRITER_8B,
    "fibo": _WRITER_4B,
    "krea2": _WRITER_4B,
    "minimax": "qwen3.5_9b_w4a8_gptq.safetensors",
    "ideogram46": _WRITER_8B,
    "zimage": "qwen3.5_9b_w4a8_gptq.safetensors",
}
# Replace Background: RMBG-3.0 cuts the subject out; without it only this function is grey
CUT_SUBJECT = CUTOUT_FILES["rmbg3"]
CUT_SUBJECT_NODES = tuple(cutout_nodes("rmbg3"))
_CUT_OWN_LLM = ModeSpec(
    optional=("birefnet.safetensors", "rmbg-2.0.safetensors")
)  # the same without the 9B fallback, for every model: the 9B fallback is no longer listed anywhere (Fibo, Flux 3 and Qwen 6.11., Flux 2 6.11. evening)

# Qwen Remove with PrunaAI's remove LoRA on the Turbo LoRA (remove probe 19.12.: 35 of 40 fault-free good against 28):
# offered and used only while our own Qwen file runs, not a Turbo variant the user linked (untested with it)
PRUNA_REMOVE = "qwen\\p_q_image_2.1_remove_object_8_steps_v0.1_comfyui_bf16.safetensors"
QWEN_TURBO_LORA = "qwen\\qwen_image_2.1_turbo_lora_avg_rank_178_bf16.safetensors"
QWEN_BASE = "qwen_image_2.1_int8_convrot.safetensors"
PRUNA_USE = "Better Remove in our tests; the other functions don't use it. Needs the Turbo LoRA."
BASE_ONLY = {PRUNA_REMOVE: QWEN_BASE}  # files listed only while this file of ours runs (no variant in its place)

PARKED_BACKGROUND = {"flux3": ModeSpec(requires=CUT_SUBJECT, nodes=CUT_SUBJECT_NODES, alone=True)}  # models.py says why

TABS: dict[str, TabSpec] = {
    "flux3": TabSpec(
        required=("flux3-image-klein-int8-convrot.safetensors", "qwen3vl_4b_int8_convrot.safetensors", _UPS),
        modes={
            "txt2img": ModeSpec(optional=(_UPSAMPLER,)),
            # Layout to Image (LB2b, 3.12.): the KJNodes FLUX.3 builder, no writer; an older KJNodes greys out only this function
            # (the upsampler: the shared Text to image graph names it, the writer never runs here)
            "layout": ModeSpec(optional=(_UPSAMPLER,), nodes=("Flux3PromptBuilderKJ",), alone=True),
            # Remove (user 16.11., choice a): the upsampler writes the instruction for the typed object (E) and names the object of
            # an empty field. A required file of a mode that is not "alone": missing, the whole model is locked. The describe
            # graph loads it, not the edit workflow (tests/test_detection.py knows the writer files of Remove)
            "remove": ModeSpec(requires=(_UPSAMPLER,)),
            "outpaint": ModeSpec(requires=("Flux 3\\flux-3-image-klein-outpaint.safetensors",), alone=True),
            # SeedVR2 pre-cleaning is a switch that starts off: the mode runs without its files (they are optional and the
            # switch is greyed out while they are missing, user 30.10.)
            # 4x UltraSharp is on by default (user 2.11.), so it is a required file
            "upscale": ModeSpec(
                requires=("Flux 3\\flux-3-image-klein-restore.safetensors", "4x-UltraSharpV2.safetensors"),
                optional=("seedvr2_3b_int8_convrot.safetensors", "seedvr2_ema_vae_fp16.safetensors"),
                nodes=("ColorMatch",),
                alone=True,
            ),
            "refine": ModeSpec(
                requires=("Flux 3\\flux-3-image-klein-restore.safetensors",), alone=True
            ),  # the Restore LoRA of Upscale, on (user 22.11.)
            "multi_edit": _CUT_OWN_LLM,  # no 9B fallback file in the list (user 6.11.)
            "sketch": _SKETCH,
            "scribble": _SKETCH,  # the tab Scribble on photo: the same workflow and files as Sketch (plan B)
        },
        optional=(_TAEF2,),
    ),
    "flux2": TabSpec(
        required=("flux-2-klein-9b_int8_convrot.safetensors", "qwen_3_8b_fp8mixed.safetensors", _UPS),
        modes={
            "txt2img": ModeSpec(
                optional=("qwen3vl_4b_int8_convrot.safetensors",)
            ),  # the prompt writer: Qwen3-VL 4B (user 6.11.; the Flux 3 upsampler before)
            "upscale": ModeSpec(
                requires=_ULTRA, nodes=("ColorMatch",), alone=True, nodes_lock=True
            ),  # always in tiles, colours matched by KJNodes (user 12.11.); the pack is a must
            "refine": ModeSpec(requires=_ULTRA, alone=True),
            "harmonize": ModeSpec(requires=(_FLUX2_HARMONIZE,), alone=True),
            "multi_edit": _CUT_OWN_LLM,  # no 9B fallback file in the list (user 6.11.)
            "sketch": ModeSpec(requires=("qwen3vl_4b_int8_convrot.safetensors",), alone=True),  # its writer (10.11.)
            "scribble": ModeSpec(
                requires=("qwen3vl_4b_int8_convrot.safetensors",), alone=True
            ),  # the tab Scribble on photo: the same workflow and files as Sketch (plan B)
            "vary": ModeSpec(requires=(VARY_WRITERS["flux2"],), alone=True),  # its prompt writer, as in Sketch
        },
        optional=(_TAEF2,),
    ),
    "qwen": TabSpec(
        required=("qwen_image_2.1_int8_convrot.safetensors", "qwen_image_2.1_vae_bf16.safetensors"),
        modes={
            "txt2img": ModeSpec(
                requires=("qwen3vl_8b_int8_convrot.safetensors",), optional=("qwen3.5_9b_w4a8_gptq.safetensors",)
            ),
            "edit": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",)),
            "inpaint": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",)),
            "outpaint": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",)),
            "multi_edit": ModeSpec(
                requires=("qwen3vl_8b_int8_convrot.safetensors",), optional=_CUT_OWN_LLM.optional
            ),  # runs the edit graph; no 9B fallback file in the list (user 6.11.)
            "remove": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",), optional=(PRUNA_REMOVE,)),
            "upscale": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",)),
            "refine": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors",)),
            "vary": ModeSpec(requires=(VARY_WRITERS["qwen"],)),
            "harmonize": ModeSpec(requires=("qwen3vl_8b_int8_convrot.safetensors", _QWEN_LIGHT), alone=True),
            "sketch": ModeSpec(
                requires=("qwen3vl_8b_int8_convrot.safetensors", "qwen3.5_9b_w4a8_gptq.safetensors"), alone=True
            ),  # its writer w4a8 (16.11. evening, no upsampler)
            "scribble": ModeSpec(
                requires=("qwen3vl_8b_int8_convrot.safetensors", "qwen3.5_9b_w4a8_gptq.safetensors"), alone=True
            ),  # the tab Scribble on photo: the same workflow and files as Sketch (plan B)
        },
        optional=("qwen\\qwen_image_2.1_turbo_lora_avg_rank_178_bf16.safetensors", "taeqi2_1_decoder.pth"),
    ),  # no 9B int8 fallback in the list (user 6.11.): Describe uses the w4a8 writer of Qwen Text to image
    "fibo": TabSpec(
        required=("fibo2_edit_turbo_int8_convrot.safetensors", "qwen3vl_4b_int8_convrot.safetensors", _UPS),
        modes={
            "upscale": ModeSpec(requires=("4x-UltraSharpV2.safetensors",), nodes=("ColorMatch",), alone=True)
        },  # no Multi image edit since 5.12.      # "4x UltraSharp first" starts on (user 7.11.): a required file. Fibo describes with its own 4B writer (user 6.11.): the 9B file is not listed
        optional=(_TAEF2,),
    ),
    "krea2": TabSpec(
        required=(
            "krea2_turbo_int8_convrot.safetensors",
            "qwen3vl_4b_int8_convrot.safetensors",
            "qwen_image_vae.safetensors",
        ),
        optional=("lighttaew2_1.safetensors",),
    ),  # live preview of the Wan 2.1 latent; its own 4B writer describes (6.11.)
    "moss": TabSpec(
        required=(
            "moss_image_sft_int8_convrot.safetensors",
            "qwen3.5_9b_w4a8_gptq.safetensors",
            "flux2-vae_small.safetensors",
        ),
        # The UltraReal LoRA is on at the start, but a switch: without the file it is off and grey, MOSS runs
        modes={
            "txt2img": ModeSpec(optional=(_MOSS_ULTRA,)),
            # Layout to Image (LB1, 30.11.): the KJNodes builder; an older KJNodes greys out only this function (9A)
            "layout": ModeSpec(optional=(_MOSS_ULTRA,), nodes=("MossImagePromptBuilderKJ",), alone=True),
        },
        optional=("Moss\\lora_dmd2.safetensors", _TAEF2),
    ),  # its own required 9B writer describes (6.11.)
    # MiniMax H3 Image (PLAN 2.0b, user 10.11.): UNet int8 ConvRot, text encoder nvfp4 (user 14.11.: probe on a 4070 Ti SUPER; nvfp4 runs on Ada too), VAE. The prompt writer (Qwen 3.5 9B w4a8)
    # starts off in every function (user 17.11.), so it is optional: the "Enhance my Prompt with LLM" switch is greyed out
    # while it is missing; it runs without thinking (user 15.12., way B)
    "minimax": TabSpec(
        required=(
            "minimax_h3_image_pruned_int8_convrot.safetensors",
            "qwen3vl_32b_minimax_h3_nvfp4_awq.safetensors",
            "minimax_h3_image_vae_fp16.safetensors",
        ),
        optional=("qwen3.5_9b_w4a8_gptq.safetensors",),
        modes={
            "multi_edit": ModeSpec(optional=_CUT_OWN_LLM.optional),
            # Expand (user 4.12.): ausboss' outpaint LoRA, needed by this function only; missing (also when the file
            # linked in the settings is not found), only Expand is locked, MiniMax stays (G47, user 8.12.)
            "outpaint": ModeSpec(requires=("MiniMax\\minimax-h3-image-outpaint.safetensors",), alone=True),
            "vary": ModeSpec(requires=(VARY_WRITERS["minimax"],), alone=True),  # its prompt writer, optional elsewhere
            # Fill (15.12.): its empty field (way M3) runs with the same LoRA; missing, only Fill is locked as well
            "inpaint": ModeSpec(requires=("MiniMax\\minimax-h3-image-outpaint.safetensors",), alone=True),
        },
    ),
    # Ming Image 0.2 Design (MI2, user 30.11.; docs/archiv/ming-image.md): DiT int8 ConvRot, text encoder Ling mini 2.0 w4a8
    # (user 30.11.: w4a8, not int8), VAE; core nodes of ComfyUI 0.45; no prompt writer yet (user 30.11.: "erst ohne")
    "ming": TabSpec(
        required=(
            "ming_image_0.2_design_int8_convrot.safetensors",
            "ming_image_0.2_ling_mini_2.0_w4a8.safetensors",
            "ming_image_vae_bf16.safetensors",
        ),
        # Text to image only since 5.12.; its graph has no Ming node, so the Edit node (core since ComfyUI 0.45, as Ming
        # itself) stays the check: an older ComfyUI locks Ming and says to update
        modes={"txt2img": ModeSpec(nodes=("TextEncodeMingImageEdit",))},
    ),
    # Z-Image Turbo (ZI2, user 3.12.; docs/archiv/z-image.md): DiT int8 ConvRot, text encoder Qwen 3 4B fp8_mixed (user 3.12.:
    # "fp8"), the Flux 1 VAE ae; core nodes only. Its prompt writer is the same encoder file (TextGenerate);
    # that one reads no pictures, so Vary Image needs a file of its own
    "zimage": TabSpec(
        required=("z_image_turbo_int8_convrot.safetensors", "qwen_3_4b_fp8_mixed.safetensors", "ae.safetensors"),
        optional=(VARY_WRITERS["zimage"],),
        modes={"vary": ModeSpec(requires=(VARY_WRITERS["zimage"],), alone=True)},
    ),
    # Anima (IA2, 3.12.) runs in Custom model since CM5 (user 4.12.): no tab, no download; the user brings its files
    # Ideogram 4 (LB3, user 30.11.): two int8 ConvRot models, the Qwen3-VL 8B int8 encoder of Qwen Image, the Flux 2 VAE; the
    # JSON prompt comes from its own encoder as the writer in Text to image (user 1.12.) and from the KJNodes builder in
    # Layout to Image; an older KJNodes or ComfyUI locks the model (as before)
    "ideogram": TabSpec(
        required=(
            "ideogram4_int8_convrot.safetensors",
            "ideogram4_unconditional_int8_convrot.safetensors",
            "qwen3vl_8b_int8_convrot.safetensors",
            _UPS,
        ),
        modes={
            "txt2img": ModeSpec(nodes=("Ideogram4Scheduler", "DualModelGuider", "TextGenerate")),
            "layout": ModeSpec(nodes=("Ideogram4PromptBuilderKJ", "Ideogram4Scheduler", "DualModelGuider")),
        },
    ),
    # Ideogram 4.6 (user 9.12.): one int8 ConvRot model, its Magic Prompt LoRA on the Qwen3-VL 8B int8 encoder, the Flux 2
    # VAE; the Magic Prompt and Snapback nodes are core since ComfyUI 0.48 (an older ComfyUI locks the model and says to update)
    "ideogram46": TabSpec(
        required=("ideogram_4.6_int8_convrot.safetensors", "qwen3vl_8b_int8_convrot.safetensors", _UPS),
        # the Magic Prompt LoRA: every function with the writer; Layout to Image, Vary, Expand and Upscale run without it
        modes={
            "txt2img": ModeSpec(
                requires=(_IDEO46_LORA,),
                nodes=("Ideogram46MagicPrompt", "Ideogram4Scheduler"),
                alone=True,
                nodes_lock=True,
            ),
            "edit": ModeSpec(
                requires=(_IDEO46_LORA,),
                nodes=("Ideogram46MagicPrompt", "Ideogram46Snapback", "ReferenceMultiLatent"),
                alone=True,
                nodes_lock=True,
            ),
            "inpaint": ModeSpec(
                requires=(_IDEO46_LORA,),
                nodes=("Ideogram46MagicPrompt", "Ideogram46Snapback", "ReferenceMultiLatent"),
                alone=True,
                nodes_lock=True,
            ),
            "multi_edit": ModeSpec(
                requires=(_IDEO46_LORA,),
                optional=_CUT_OWN_LLM.optional,
                nodes=("Ideogram46MagicPrompt", "Ideogram46Snapback", "ReferenceMultiLatent"),
                alone=True,
                nodes_lock=True,
            ),
            **{
                k: ModeSpec(
                    requires=(_IDEO46_LORA,),
                    nodes=("Ideogram46MagicPrompt", "Ideogram46Snapback", "ReferenceMultiLatent"),
                    alone=True,
                    nodes_lock=True,
                )
                for k in ("remove", "sketch", "scribble")
            },  # the Edit graph too (user 10.12.; Sketch and Scribble 20.12.)
            "layout": ModeSpec(nodes=("Ideogram4PromptBuilderKJ", "Ideogram4Scheduler")),
            "vary": ModeSpec(nodes=("Ideogram4Scheduler", "TextGenerate")),  # its own encoder describes
            "outpaint": ModeSpec(
                requires=(_IDEO46_OUTPAINT,), nodes=("Ideogram4Scheduler", "ReferenceMultiLatent"), alone=True
            ),
            # alone: the LoRA comes from a single author and may go away, the model stays usable without it
            "upscale": ModeSpec(
                requires=(_IDEO46_RESTORE,),
                nodes=("Ideogram4Scheduler", "ReferenceMultiLatent", "ColorMatch"),
                alone=True,
            ),
            "background": ModeSpec(
                requires=(_IDEO46_LORA, *CUT_SUBJECT),
                nodes=("Ideogram46MagicPrompt", "Ideogram46Snapback", "ReferenceMultiLatent", *CUT_SUBJECT_NODES),
                alone=True,
            ),
        },
    ),
    # Kandinsky ImageSR 2.0 (user 15.12.; kandinsky.py): Upscale and Refine Image, ComfyUI's own nodes since 0.50
    kandinsky.KEY: TabSpec(
        required=(kandinsky.STANDARD, kandinsky.VAE),
        modes={m: ModeSpec(nodes=kandinsky.NODES) for m in ("upscale", "refine")},
    ),
    # SDXL (SX3, user 30.11.): no fixed files, any SDXL checkpoint counts (ANY_CHECKPOINT, inventory.tab_status); only the
    # live preview decoder of the SDXL latent is optional (user 3.12.: "taesdxl ... in preview modellliste geben")
    "sdxl": TabSpec(required=(), optional=(_TAESDXL,)),
}
# models with no fixed files that are free once a checkpoint of their kind is found and not hidden (an exception to the
# standard-files rule, user 29.11.; SDXL: pccomfy/sdxl.py)
ANY_CHECKPOINT = ("sdxl",)


def used_by(name: str) -> list[str]:
    """The models (keys, in the order of TABS) whose list names this file, as a required or optional one."""
    out = []
    for key, t in TABS.items():
        names = set(t.required) | set(t.optional)
        for ms in t.modes.values():
            names |= set(ms.requires) | set(ms.optional)
        if name in names:
            out.append(key)
    return out


def preview_decoder(key: str) -> str:
    """The live preview decoder (TAESD) of a model: "" when it has none."""
    t = TABS.get(key)
    return next((n for n in (t.optional if t else ()) if n in FILES and FILES[n].kind == "preview"), "")


def tab_required(key: str) -> tuple:
    """The files a whole tab needs (what ``models.Model.requires`` carries)."""
    return TABS[key].required if key in TABS else ()


def mode_extra(key: str, mode: str) -> tuple:
    t = TABS.get(key)
    return t.modes[mode].requires if t and mode in t.modes else ()


def mode_required(key: str, mode: str) -> tuple:
    """Everything one mode needs: the tab's files plus the mode's own."""
    return tab_required(key) + mode_extra(key, mode)


def mode_alone(key: str, mode: str) -> bool:
    """True when a missing file of this mode greys out only the mode (ModeSpec.alone), not the whole model."""
    t = TABS.get(key)
    return bool(t and mode in t.modes and t.modes[mode].alone)


def mode_nodes_lock(key: str, mode: str) -> bool:
    """True when a missing node of this mode locks the model all the same (ModeSpec.nodes_lock)."""
    t = TABS.get(key)
    return bool(t and mode in t.modes and t.modes[mode].nodes_lock)


def mode_optional(key: str, mode: str) -> tuple:
    t = TABS.get(key)
    if t is None:
        return ()
    return t.optional + (t.modes[mode].optional if mode in t.modes else ())


def mode_nodes(key: str, mode: str) -> tuple:
    t = TABS.get(key)
    return t.modes[mode].nodes if t and mode in t.modes else ()


# The "LLM" button under the prompt describes the picture with the text model the chosen model already uses (user 30.10.),
# so nobody downloads another one. Image input checked live 30.10. for all of these. The last one is the fallback.
DESCRIBE_WRITERS = {
    "fibo": ("qwen3vl_4b_int8_convrot.safetensors",),  # the prompt writer of Fibo 2 too (user 6.11.)
    "qwen": ("qwen3.5_9b_w4a8_gptq.safetensors",),
    "moss": ("qwen3.5_9b_w4a8_gptq.safetensors",),
    "flux2": ("qwen3vl_4b_int8_convrot.safetensors",),  # the Flux 2 prompt writer too (user 6.11.)
    "flux3": ("qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors",),
    "krea2": (
        "qwen3vl_4b_int8_convrot.safetensors",
    ),  # the same file as Fibo and Flux 3 (user 6.11.; Krea 2 used the fp8 file before)
    "minimax": ("qwen3.5_9b_w4a8_gptq.safetensors",),  # its prompt writer (PLAN 2.0b)
}


def describe_writers(model_key: str) -> tuple[str, ...]:
    """The text model files that can describe a picture for this model, best first (its own writer, then the fallback)."""
    own = DESCRIBE_WRITERS.get(model_key, ())
    return own + tuple(n for n in (DESCRIBE_FALLBACK,) if n not in own)


DESCRIBE_NAMES = {  # short names of the text models (tests/live_remove_name.py)
    "qwen3.5_9b_int8_convrot.safetensors": "Qwen 3.5 9B int8 ConvRot",
    "qwen3.5_9b_w4a8_gptq.safetensors": "Qwen 3.5 9B w4a8 GPTQ",
    "qwen3.5_9b_flux3_prompt_upsampler_w4a8.safetensors": "Flux 3 prompt upsampler (Qwen 3.5 9B)",
    "qwen3vl_4b_int8_convrot.safetensors": "Qwen3-VL 4B int8 ConvRot",
}


# What a file that is no standard file is for, shown in brackets after the file under "Needed for additional features" and in
# the README's optional tables (user 16.11.: per file, not in the heading). The same file does different things in different
# models, so the phrase is per model; the names are the user's (16.11.: "Describe Canvas" for the icon next to the prompt,
# "Describe Multi Image Slot" for the button at a reference picture, "Enhance my Prompt with LLM"), the function names of
# MODE_LABELS and the LoRA switch of the workflow. tests/test_settings_ui.py wants a phrase for every such file.
_DESCRIBES = "Describe Canvas, Describe Multi Image Slot"
_ENHANCE_DESCRIBE = f"Enhance my Prompt with LLM, {_DESCRIBES}"
_SKETCHES = "Sketch to image, Scribble on photo, Scribble with reference"  # Scribble with reference: the same files (user 28.11., README check W6)
_BACKGROUND = "Replace Background"
FEATURE_USE_BY_MODEL = {
    "ideogram46": {
        _IDEO46_LORA: "all functions except Layout to Image, Vary Image, Expand Image and Upscale",
        _IDEO46_OUTPAINT: "Expand Image",
        _IDEO46_RESTORE: "Upscale",
        "rmbg3_int8_convrot.safetensors": _BACKGROUND,
        "qwen3vl_4b_int8_convrot.safetensors": _BACKGROUND,  # RMBG-3.0's text encoder
    },
    "flux3": {
        "rmbg3_int8_convrot.safetensors": _BACKGROUND,
        _UPSAMPLER: f"{_ENHANCE_DESCRIBE}, {_SKETCHES}",  # a standard file since Remove needs it (16.11.); README: also "Remove"
        "seedvr2_3b_int8_convrot.safetensors": "SeedVR2 pre-cleaning in Upscale",
        "seedvr2_ema_vae_fp16.safetensors": "SeedVR2 pre-cleaning in Upscale",
        "Flux 3\\flux-3-image-klein-outpaint.safetensors": "Expand Image",
        "Flux 3\\flux-3-image-klein-restore.safetensors": "Upscale, Refine Image",
        "4x-UltraSharpV2.safetensors": "Upscale",
    },
    "flux2": {
        "qwen3vl_4b_int8_convrot.safetensors": f"{_ENHANCE_DESCRIBE}, {_SKETCHES}, Vary Image",
        _ULTRA[0]: "Upscale, Refine Image",
        _FLUX2_HARMONIZE: "Harmonize",
    },
    "qwen": {
        "qwen3.5_9b_w4a8_gptq.safetensors": f"{_ENHANCE_DESCRIBE}, {_SKETCHES}",  # Sketch writer since 16.11. evening
        "qwen\\qwen_image_2.1_turbo_lora_avg_rank_178_bf16.safetensors": "Turbo LoRA",
        PRUNA_REMOVE: PRUNA_USE,
        _QWEN_LIGHT: "Harmonize",
    },
    "moss": {"Moss\\lora_dmd2.safetensors": "Turbo LoRA", _MOSS_ULTRA: "UltraReal LoRA (more realistic photos)"},
    "fibo": {"4x-UltraSharpV2.safetensors": "Upscale"},
    "zimage": {"qwen3.5_9b_w4a8_gptq.safetensors": "Vary Image"},
    "minimax": {
        "qwen3.5_9b_w4a8_gptq.safetensors": f"{_ENHANCE_DESCRIBE}, Vary Image",  # optional since 17.11. (the writer starts off everywhere)
        "MiniMax\\minimax-h3-image-outpaint.safetensors": "Expand Image, Fill Selection",
    },  # Expand (G47, 8.12.), Fill (15.12.)
}
# files shared by several models (the "Additional models" page and the README's Remove background table)
FEATURE_USE = {
    "taef2_decoder.pth": "live preview",
    "taeqi2_1_decoder.pth": "live preview",
    "taesdxl_decoder.pth": "live preview",
    "lighttaew2_1.safetensors": "live preview",
    DESCRIBE_FALLBACK: _DESCRIBES,
    "birefnet.safetensors": "Cut out (BiRefNet)",
    "rmbg-2.0.safetensors": "Cut out (RMBG-2.0)",
    "sam3.1_multiplex_fp16.safetensors": "Cut out (SAM 3, select by click)",
    "rmbg3_int8_convrot.safetensors": "Cut out (RMBG-3.0), Replace Background",
}


def feature_use(model_key: str, name: str) -> str:
    """What ``name`` is for in the model ``model_key`` ("" when nothing is known)."""
    return FEATURE_USE_BY_MODEL.get(model_key, {}).get(name) or FEATURE_USE.get(name, "")


# GGUF weights as an alternative to the main model file (user 5.11.): only a link to the Hugging Face page, shown under the
# model's weights in the settings window. GGUF files link like any other file (the chain symbol) and need ComfyUI-GGUF.
# model key -> page. The files tested by the user: Krea 2 Q3_K_M (vantagewithai), Fibo Q5_K_M (Abiray), Flux 2 Klein Q4_K_M.
GGUF_PAGES = {
    "krea2": "https://huggingface.co/vantagewithai/Krea-2-Turbo-GGUF",
    "fibo": "https://huggingface.co/Abiray/Fibo-2.0-edit-turbo-GGUF",
    "flux2": "https://huggingface.co/unsloth/FLUX.2-klein-9B-GGUF",
}

CORE = "ComfyUI itself"  # how a pack below starts whose nodes come with a newer ComfyUI
# node class prefix -> (pack, where to get it). Only what the shipped workflows use.
KJ_NODE = "ColorMatch"  # by this class PxC sees whether ComfyUI-KJNodes is installed
NODE_PACKS = (
    *((n, *kandinsky.NEEDS) for n in kandinsky.NODES),
    ("SeedVR2", "ComfyUI itself (SeedVR2 nodes): update ComfyUI", "https://github.com/comfyanonymous/ComfyUI"),
    (
        "TextEncodeMingImageEdit",
        "ComfyUI itself (Ming nodes, 0.45 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "Ideogram4Scheduler",
        "ComfyUI itself (Ideogram 4 nodes, 0.46 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "DualModelGuider",
        "ComfyUI itself (Ideogram 4 nodes, 0.46 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "Ideogram46",
        "ComfyUI itself (Ideogram 4.6 nodes, 0.48 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "TextGenerateV2",
        "ComfyUI itself (text model nodes, 0.46 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "TextEncodeFibo2",
        "ComfyUI itself (Fibo 2.0 nodes, 0.46 or newer): update ComfyUI",
        "https://github.com/comfyanonymous/ComfyUI",
    ),
    (
        "Ideogram4PromptBuilderKJ",
        "ComfyUI-KJNodes (a newer version)",
        "https://github.com/kijai/ComfyUI-KJNodes",
    ),  # Ideogram 4 (LB3)
    (
        "MossImagePromptBuilderKJ",
        "ComfyUI-KJNodes (a newer version)",
        "https://github.com/kijai/ComfyUI-KJNodes",
    ),  # Layout to Image (LB1)
    (
        "Flux3PromptBuilderKJ",
        "ComfyUI-KJNodes (a newer version)",
        "https://github.com/kijai/ComfyUI-KJNodes",
    ),  # Layout to Image with Flux 3 (LB2b)
    (
        "ColorMatch",
        "ComfyUI-KJNodes",
        "https://github.com/kijai/ComfyUI-KJNodes",
    ),  # Flux 3 Upscale, Flux 2 Upscale (always tiles; locks Flux 2 without the pack) and Fibo Upscale tiles: colours back to your picture
)
# GrowMaskWithBlur (KJNodes) and MaskBoundingBox+ (ComfyUI_essentials) were listed here but no workflow uses them (11.11.,
# docs/archiv/befunde-11-11.md section 2); the only custom node pack is ComfyUI-KJNodes
# (tests/test_upscale_std.py).


def node_pack(cls: str) -> tuple[str, str] | None:
    for prefix, pack, url in NODE_PACKS:
        if cls.startswith(prefix):
            return pack, url
    return None


# No credits list (user 16.11.: absolute minimum); the licence files of code shipped with the plugin sit in pccomfy/assets
# and the repo root, tools/export_release.py checks they go along.
