# Documentation / Usage Tips

[← Back to the README](../README.md)

You pick a **function** at the top, type a prompt and press **Generate**. PxC sends the picture (or the selection)
to ComfyUI and puts the result back into PhotoCraft as a new layer in a group, with a soft layer mask where that makes sense.

On this page: [General tips](#general-tips) · [Which model offers which function](#which-model-offers-which-function) · [Model files](#model-files) · [Functions at a glance](#functions-at-a-glance) (every function and mode with its tips) · [Tips per model](#tips-per-model) · [Your models](#your-models) (older model files) · [More features](#more-features) · [Shortcuts](#shortcuts)

## General tips

- **Edit first:** do your edits first and run [Upscale](#upscale) at the end, not the other way round.
- **Is the photo already large?** Work with several small selections instead of one big one.
- **Only one thing should change?** Select it and use [Fill Selection](#fill-selection), not Edit image: the rest of your picture stays as it is.
- **One change per run.** Two or three short edits in a row are easier to control than one long prompt with everything in it.
- **Not happy with the result?** Press Generate again before you rewrite the prompt: with the seed at -1 (random) every run gives a new result. Then try another model; each has its own strengths.
- **Results are layers.** Your picture stays untouched below. Where the result has a layer mask, paint on it to bring back parts of your original.
- **The first run with a model takes longer**, because ComfyUI loads it first.

## Which model offers which function

Not every model offers every function or mode: Krea, for example, only does Text to Image and Vary Image. Every function and model starts with its tested settings; change them under Advanced settings if you like.

| | Flux 3 | Flux 2 | Qwen Image 2.1 | Fibo | Krea 2 | MOSS | MiniMax | Z-Image | Ideogram 4 | Ideogram 4.6 | Kandinsky |
|---|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|:-:|
| Text to Image | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ | |
| Layout to Image (draw boxes) | ✓ | | | | | ✓ | | | ✓ | ✓ | |
| Fill Selection | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | ✓ | |
| Upscale (new file) | ✓ | ✓ | ✓ | ✓ | | | | | | ✓ | ✓ |
| Refine Image (same size) | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | | ✓ |
| Edit › Edit image | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | ✓ | |
| Edit › Multi image edit (experimental) | ✓ | ✓ | ✓ | | | | ✓ | | | ✓ | |
| Edit › Sketch to image | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | ✓ | |
| Edit › Scribble on photo | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | ✓ | |
| Edit › Scribble with reference | ✓ | ✓ | ✓ | | | | | | | | |
| Remove Selection | ✓ | ✓ | ✓ | ✓ | | | | | | ✓ | |
| Replace Background | | | | | | | | | | ✓ | |
| Harmonize | | ✓ | ✓ | | | | | | | | |
| Vary Image | ✓ | ✓ | ✓ | ✓ | ✓ | | ✓ | ✓ | | ✓ | |
| Expand Image | ✓ | ✓ | ✓ | ✓ | | | ✓ | | | ✓ | |

## Model files

- **Download missing files** (gear window ▸ the model) gets each model as one pack, every file in the right ComfyUI folder. A few files of Flux 3, Ideogram 4.6 and Flux 2 need a login: they open in your browser, and you save them in the folder PxC names. The lists for downloading by hand are on [Model downloads](model-downloads.md).
- Already have a model? Pick your own file in the gear window ▸ Model Links: bf16, fp8, nvfp4, or GGUF with [ComfyUI-GGUF](https://github.com/city96/ComfyUI-GGUF).
- Keep your models in a shared folder or under other names? **Link** picks the file; for symlinks and the live preview decoders see [Model files and their folders](models-map.md) (path, size and SHA-256 of every standard file, also as [plain text](models-map.txt)).
- Eight other versions (Qwen Image 2.1 Turbo, MOSS Image Base, Kromoss, Fibo 2.0 Dev, Krea 2 Turbo fp8, MiniMax H3 w4a8, Z-Image Base, Kandinsky ImageSR INT8) are recognised and run with their model-card settings.
- **Hide this model** is for models you do not use; **Find damaged files** (Model Links ▸ ⋯) checks your model files when a download may be broken.

## Functions at a glance

<a id="text-to-image"></a>

### <img src="../readme-images/icons/text-to-image.png" alt="" width="20" height="20">&nbsp; Text to Image

- A new picture from text only, as a new layer.
- With **Denoise** below 1.0 it starts from the picture open in PhotoCraft and keeps more of it the lower you go (image to image). Qwen Image keeps much more of your picture than the other models at the same value.
- Want a variation of a picture you already have? [Vary Image](#vary-image) does that with one click: it describes the picture for you and sets the right Denoise.
- **Prompt Templates** add a ready-made style ([examples](styles.md)).
- MOSS Image: 35 steps give the most detail.

<a id="layout-to-image"></a>

### <img src="../readme-images/icons/layout.png" alt="" width="20" height="20">&nbsp; Layout to Image

- Press **Draw layout** (or L) and draw boxes where objects, people and texts go; describe each box.
- The prompt field describes the whole scene and its style.
- **Load canvas as background** (over the canvas in the Layout window) puts your PhotoCraft picture behind the boxes, so you can draw them where things are; the **Opacity** slider beside it sets how strongly it shows, **Remove** takes it away.
- **Templates** in the Layout window save the boxes with the prompt and load them again; they also save and load a layout as a JSON file.
- Supported by Ideogram 4.6, Ideogram 4, MOSS Image and Flux 3.

<a id="expand-image"></a>

### <img src="../readme-images/icons/expand.png" alt="" width="20" height="20">&nbsp; Expand Image

- Extend the canvas with the Crop tool and fill the new area white.
- PxC paints the new area.
- Leave the prompt empty, or describe only the surroundings (place, light), never the main subject.

<a id="fill-selection"></a>

### <img src="../readme-images/icons/fill.png" alt="" width="20" height="20">&nbsp; Fill Selection

- Changes only the area you select. Choose one of two buttons over the prompt ("Add something new" is chosen at first). Both work with Ideogram 4.6, Qwen Image 2.1, Flux 3, Flux 2, Fibo and MiniMax H3 Image.
- **Prompt Templates** has ready sentences for both buttons, with and without a reference image; click one and type over the selected word.
- Fill and Remove make three variants (×3); a small window shows them, one click puts that one in PhotoCraft. If none fits, run again.

#### Add something new

- **Without a prompt this is Generative Fill as in Photoshop:** leave the prompt empty and the selection is filled to blend into its surroundings, for example to cover a stain, replace part of a landscape or remove an object. It works with every model that can edit pictures: Ideogram 4.6, Qwen Image 2.1, Flux 3, Flux 2, Fibo and MiniMax H3 Image.
- **With a prompt** it puts a new object into the selection. Describe only what should appear in the selection: "a red bicycle", not "a street with a red bicycle".
- Draw the selection about the size the new object should have.
- **With a reference image** (Ideogram 4.6, Qwen Image 2.1, Flux 2, Flux 3, MiniMax H3 Image; experimental with Flux 3): put one image into the slot under the prompt and say what to do with it, e.g. "place the cup from image 2 on the table" (type @ to pick its name).
- **Context matters most here**, so it stands right under Generate: the new object is not in the picture yet, and the model judges its size, light and shadow only from the surroundings it sees around your selection. A new object that casts a shadow or gives off light changes more of the picture than the selection. Is its shadow or light cut off? Raise **Context** or select a larger area.

#### Edit what's there

- Changes only what is already in the selection, e.g. "make the table marble". It needs a prompt and sends it as you wrote it.
- The result may reach past the selection where the new object is larger.
- **With a reference image** (Ideogram 4.6, Qwen Image 2.1, Flux 2, Flux 3, MiniMax H3 Image): name both images, e.g. "make the jacket in image 1 the pattern of image 2" or "replace the tree in image 1 with the baobab tree from image 2".
- **Context matters less here**, so it stays in the Advanced settings: what you change is already in the selection and shows the model its size, light and place. More Context only spreads the model's pixels over a larger area, which makes a large selection softer and the run slower.
- Ideogram 4.6 runs Magic Prompt here unless you untick "Enable Magic Prompt": it usually helps, but can change more than you asked for. Unticked, some edits fail.

<a id="remove-selection"></a>

### <img src="../readme-images/icons/remove.png" alt="" width="20" height="20">&nbsp; Remove Selection

- Draw a selection around any object, with a little margin, and name it in the prompt field ("car"). It is removed and the background is filled in.
- Select the whole object with a little margin, its shadow included (a part outside the selection stays).
- Name it in a word or two ("lamp", "dump truck"). Describing the surroundings ("held in the hand") can remove them too.
- Keep other objects out of the selection: what reaches into it often goes as well.
- A rest is left? Pick another of the three variants, or run Remove again on the result.
- **Qwen Image 2.1 and Ideogram 4.6 need the name** of what to remove. To fill a selection without naming anything, use [Fill Selection](#fill-selection) with an empty prompt.
- Large selections on large photos can come out softer: a smaller selection, or less **Context**, keeps them sharp.
- Qwen Image 2.1 and Flux 2 Klein remove most reliably; Flux 3 Klein and Fibo sometimes leave part of the object; Flux 3 with an empty prompt works well.

<a id="replace-background"></a>

### <img src="../readme-images/icons/background.png" alt="" width="20" height="20">&nbsp; Replace Background

- Describe only the new background ("a snowy winter forest"). PxC cuts your subject out with RMBG-3.0, the model paints the background, and both arrive as two layers in one group: the subject on top with an editable mask, the new background below. Your photo stays untouched. No selection needed.
- Supported by Ideogram 4.6.
- With ×2 or more all backgrounds share one group and one subject; the first one is shown, switch the others on with their eye.
- For fur or hair, say in **Made of** what the subject is made of: the edge gets see-through where it should be. For glass and other see-through objects this is still experimental: the old background can show through.
- It needs the files of RMBG-3.0 (8.4 GB, plus 4.9 GB for its text encoder if you do not have it yet; listed as optional files of the model) and ComfyUI 0.48 or newer. RMBG-3.0 is licensed CC BY-NC 4.0: **non-commercial use only**.

<a id="harmonize"></a>

### <img src="../readme-images/icons/harmonize.png" alt="" width="20" height="20">&nbsp; Harmonize

Matches a cut-out object to the picture below it: light, colors and shadow. Experimental, will be improved further.

- **Two layers are enough:** your cut-out person or object on the top layer, the picture below it. Not cut out yet? The scissors (Cut out) do it. Everything visible below counts as the picture; hidden layers are left out.
- **Place and scale it first:** Harmonize does not move or resize anything.
- **The result** is one new layer with the whole picture. Tick **Keep object on its own layer (with mask)** and the new layer shows only the object and its shadow, with a layer mask you can paint on. Your own layers stay as they are either way.
- **The prompt is ready to use**, for every object. You do not have to say what the object is.
- **Is a long shadow cut off?** Raise **Context**, right under Generate: it sets how much of the picture around the object the model may change. PxC says so in the line at the bottom when a shadow is cut off.
- **Three variants** to choose from, as in Fill Selection. Not happy? Press Generate again: earlier Harmonize results on top are ignored.
- **Small things can change:** compare the face and fine patterns with your original.
- Supported by Qwen Image 2.1 and Flux 2 (much faster). Each needs a small LoRA (168 MB and 331 MB; **Download missing files** gets it). The one for Flux 2 is for **non-commercial use only**.

<a id="edit"></a>

### <img src="../readme-images/icons/edit.png" alt="" width="20" height="20">&nbsp; Edit

Five modes in a list.

#### Edit image

- Changes the whole picture based on your prompt: good for light, weather, season or style.
- **The drawback: the model paints the whole picture anew**, so every pixel can change a little, also where you asked for nothing (faces, small text, fine details). Only Ideogram 4.6 puts the areas it did not change back from your picture.
- **To change only one thing, use [Fill Selection ▸ Edit what's there](#edit-whats-there) instead:** select it and say what should change; the rest of your picture stays as it is.
- Say what should change, not what the whole picture should become: "make the sky stormy" keeps more than "turn this into a stormy evening".
- Add "keep the layout" (or "keep the composition and the positions") to change less of the picture; it never hurts.
- Or use one of the many **Prompt Templates** (painting, comic, film look ...), which have ready-made edits.

#### Multi image edit

- Edits the picture with reference images (drop or paste images into the slots); can also create new images from a blank canvas.
- Type @ in the prompt to pick a reference image, or click the tag on a slot to put it where your cursor is.
- Name the reference by its tag ("image 2") and say where the object goes and how big it is.
- **Try [Fill Selection](#fill-selection) with a reference image first** when you want to add or replace one object: you set the place and the size with your selection, and the rest of the picture stays as it is. That may work better than Multi image edit.
- Highly experimental: the models often change more of the picture than you asked for, or get the size of an added object wrong. Use one reference image per edit and add the next one in a second run.

#### Sketch to image

- Turns a sketch on a white canvas into a picture in the style you choose under **Prompt Templates** (photo, painting, comic ...).
- Replace `SUBJECT` in the prompt box with the subject, and name the surroundings too ("a dog on the grass"), so the object sits in the scene.
- Choosing another style in Prompt Templates replaces the whole prompt: type your subject again afterwards.
- Needs the model's prompt writer file (see [Model downloads](model-downloads.md)). Fibo and MiniMax run it without one; Ideogram 4.6 needs its Magic Prompt file, but running the Magic Prompt is optional.

#### Scribble on photo

- Turns scribbles on a photo into real objects: scribble in bright red or green, or on a layer of its own; only that place changes.
- Replace `SUBJECT` in the prompt with what goes there; name the surroundings too ("a dog on the grass").

#### Scribble with reference

- Like Scribble on photo, but with a reference image: what it shows is placed where you scribbled.
- Replace `SUBJECT` with what it shows ("a beagle dog").

<a id="refine-image"></a>

### <img src="../readme-images/icons/refine.png" alt="" width="20" height="20">&nbsp; Refine Image

- The picture is cleaned up at the same size, as a new layer.
- Each model has one ready-made prompt for it in the prompt field. With Kandinsky ImageSR there is no prompt: it works at 1x, and the **Creativity** slider sets how much new detail it adds.
- **Mix Source/New** blends your plainly enlarged picture into the result. Pull it lower when the result looks over-sharp or wrinkles get too deep; higher suits buildings and landscapes. With Kandinsky ImageSR and Flux 3 it sits under Generate, with the other models in the Advanced settings. Only want another mix? With Kandinsky ImageSR or a fixed seed (Advanced settings), hide the result layer (or click Undo in PxC), change only this slider and press Generate: PxC mixes the last result again at once, without a new run.

<a id="vary-image"></a>

### <img src="../readme-images/icons/vary.png" alt="" width="20" height="20">&nbsp; Vary Image

- Makes a variation of the open picture as a new layer; composition, text and drawing style stay. **Subtle** changes the details, **Strong** changes more.
- How it works: basically Text to Image that starts from your picture instead of from pure noise. PxC writes a description of the picture as the prompt, and **Variation intensity** (Subtle or Strong) sets the denoise value, i.e. how far the model may move away from your picture. Each model has its own tested values.
- Leave the prompt empty: PxC describes your picture and shows the text in the field, where you can change it. Every Generate gives a new variation.
- The text stays when you change the model. Want a new description? Empty the field; hide or delete the last result first, because PxC describes what is visible. Models that share a text model write the same text: Flux 3, Flux 2, Fibo and Krea 2; Qwen and Ideogram 4.6; MiniMax and Z-Image.
- Supported by Flux 3, Flux 2, Qwen Image 2.1, Fibo, Krea 2, MiniMax, Z-Image and Ideogram 4.6. Z-Image and MiniMax (7.3 GB) and Flux 2 (4.9 GB) need an optional text model that describes the picture; it is in the settings of the model. A face can turn into a similar-looking person; for portraits use Ideogram 4.6 with Subtle.
- Drawings can come back almost unchanged from Flux 3 and from Flux 2 with Subtle.
- Small things the description leaves out, such as a pair of glasses, can disappear. Read the text in the field and add what matters to you.

<a id="upscale"></a>

### <img src="../readme-images/icons/upscale.png" alt="" width="20" height="20">&nbsp; Upscale

- Pick a factor (1.5x to 4x) in the row "Upscale factor". The whole picture is enlarged into a new document, up to 16 MP. Fibo goes up to 3x.
- **Ideogram 4.6** is made for small, blurry or compressed pictures: it makes them sharp again and stays close to the original. Keep the word RSTRX in the prompt. It needs one extra file (100 MB, in the settings of Ideogram 4.6).
- **Kandinsky ImageSR 2.0** enlarges 1.5x to 4x without a prompt; the **Creativity** slider (0 to 8) sets how much new detail it adds. It needs ComfyUI 0.50 or newer ([details](model-downloads.md)).
- **Mix Source/New:** lower keeps more of your original picture, higher is sharper.
- **People:** 65 to 70 % keeps skin and wrinkles natural.
- **Buildings and landscapes:** up to 80 % for more sharpness.
- **Only want another mix?** Go back to your original picture, move the slider and press Generate: with Kandinsky ImageSR or a fixed seed the new mix appears at once.

## Tips per model

What holds for one model only; tips for every model of a function stand under that function above.

### Ideogram 4.6

- **Scribble on photo:** the text asks for a shadow where the object touches the ground. For something in the air (a plane, a bird), delete that sentence, or it may get a shadow on the ground. It always runs the Magic Prompt.
- **Sketch to image:** works with and without the Magic Prompt; without it, it is about a third faster.
- **Resolution** (Fill Selection with a prompt, Remove, Replace Background, Edit): the slider under Generate sets how many pixels the model paints with. Left is quickest, right is sharper on large selections, but slower and it needs more graphics memory. The colored dot and the word beside it say how sharp the result will come back; **Auto** (blue while it is on) sets the slider for you. It replaces the "original size" setting for this model.

### MiniMax H3 Image

- **Multi image edit:** if it mixes up your two pictures (it keeps the wrong person), tick "Enhance my Prompt with LLM". A picture then takes about 20 seconds longer.

### Qwen Image 2.1

- **Remove Selection:** download the optional Pruna remove LoRA (in the Qwen settings; it also needs the Turbo LoRA). Remove then runs in 8 steps and removes more cleanly: 35 of 40 test pictures were clean, against 28 without it.

<a id="your-models"></a>

## Your models

> **These are not the state-of-the-art models.** "Your models" is an extra for older and community model files you already have. For the best results use the models PxC is built for, such as Flux 3, Qwen Image 2.1 or Ideogram 4.6 ([all models and what they can do](#which-model-offers-which-function)).

It works for **Text to Image** only, with SD 1.5, SDXL, Pony, Illustrious, NoobAI, SD 3.5, Flux 1, Chroma and Anima. This is experimental, some files may not work.

- **Add a file:** put it into ComfyUI's `checkpoints` or `diffusion_models` folder and restart ComfyUI. PxC recognises its type by itself; if it is not in the list, press **Find models** (gear window ▸ Your models).
- **Pick the right preset** there: PxC guesses it from the file name. For Turbo, Lightning and other fast SDXL files choose "SDXL · Fast (few steps)". Do pictures look burnt, grey or unfinished? Compare steps and CFG with the model's page, then try another preset.
- **A warning sign** at a file names what is missing, mostly a text encoder or VAE the file does not bring along.
- **Grey pictures from an SDXL file?** Set **Prediction** to v-prediction in the Advanced settings.
- **Negative prompt:** it only works with a CFG above 1, so not with most fast models.
- **Picture size:** SD 1.5 and SDXL draw small pictures (SD 1.5 up to 768 px per side, SDXL about 1 megapixel), and PxC scales them to your canvas. So use a canvas of about that size, and avoid very wide or tall ones: they get stretched. For a larger picture, tick **Hires fix** (SDXL only, in the Advanced settings): it opens as a new document.
- Each file keeps its own settings, negative prompt and custom LoRAs.

## More features

**Prompts**
- <img src="../readme-images/icons/palette.png" alt="" width="20" height="20">&nbsp;**Prompt Templates** add a ready-made style ([examples](styles.md)) or one of your own saved prompts.
- <img src="../readme-images/icons/describe.png" alt="" width="20" height="20">&nbsp;**Describe Canvas** (Text to Image, Refine Image): a text model describes your picture and puts the text in front of your prompt. With Ideogram, Z-Image and your own models it needs the file `qwen3.5_9b_int8_convrot.safetensors`, which PxC does not download for them.
- **Enhance my Prompt with LLM** (Text to Image; also Edit image with Fibo, MiniMax and Ideogram 4.6, Multi image edit with MiniMax and Ideogram 4.6, and Fill Selection with Fibo and, in "Edit what's there", Ideogram 4.6; with Ideogram 4.6 it is called **Enable Magic Prompt**): a text model rewrites your prompt in detail; for edits it looks at the canvas and reference images first, and **Reroll prompt** has it write a new one. In Sketch to image, Scribble on photo and Scribble with reference it reads your drawing and writes the full prompt itself (not with Fibo and MiniMax; with Ideogram 4.6, Sketch to image does it when you tick it). In Remove Selection with Flux 3, Flux 2 and Fibo it names what to remove when you leave the prompt empty.

**Results**
- **Variants:** several results as layers in one group; Fill and Remove instead show three versions in a small window beside PxC, where you pick one. A **live preview** shows the picture while it is made.
- <img src="../readme-images/icons/undo.png" alt="" width="20" height="20">&nbsp;<img src="../readme-images/icons/redo.png" alt="" width="20" height="20">&nbsp;**Undo / Redo** in the header take back or bring back the last AI result.
- <img src="../readme-images/icons/history.png" alt="" width="20" height="20">&nbsp;**History** (⋯ menu, bottom right) brings back earlier settings.
- **Clean VRAM** (⋯ menu) unloads every model from the GPU memory in ComfyUI.
- **Save every image automatically** (Other settings ▸ Save image): one tick per function. The saved pictures keep their settings: drop one on PxC to load its prompt or all its settings again.

**Selection, reference pictures and cut-out**
- <img src="../readme-images/icons/cut.png" alt="" width="20" height="20">&nbsp;**Cut out** (scissors, bottom right): one window with four tabs. **BiRefNet** and **RMBG-2.0** cut out the main object (press Compute), **SAM 3** selects what you click or name, **RMBG-3.0** draws a soft mask also for glass, hair and smoke (optionally with a note what the object is made of). With a selection, only the rectangle around it is used (lasso or rectangle). **Create layer with mask** adds a copy of the picture with the mask as a new layer; **Use as selection** makes it the selection, ready for Fill or Remove. **Grow** (bottom right) makes the blue area wider (plus) or narrower (minus) by whole pixels; press **Refresh** to see it. Needs the optional files under [Model downloads](model-downloads.md).
- Drop, paste (Ctrl+V) or add pictures to the **reference slots**; name a slot in the prompt with **@** or a click on its tag. The scissors on a slot cut out its background with BiRefNet.

**Queue, batch and team use**
- While a run is on, Generate becomes **Add to queue** (Text to Image, Layout to Image, Edit image, Replace Background, Refine Image, Vary Image, Upscale). Only more runs of the same function can wait.
- <img src="../readme-images/icons/batch.png" alt="" width="20" height="20">&nbsp;**Batch** runs Refine Image, Upscale or Edit image on all open pictures or a whole folder.
- <img src="../readme-images/icons/queue.png" alt="" width="20" height="20">&nbsp;The **queue** window (Q, or the list symbol at the bottom right) shows every waiting and running job with its progress.
- **Team use:** run ComfyUI on one strong PC or server and point several PxC installations at it (gear window ▸ Other settings ▸ ComfyUI address). The queue lists your own jobs and, read-only, the jobs of the others, and the progress bar shows how many jobs are ahead of yours.

**Settings and files**
- **Save settings** / **Load defaults** at the bottom of Advanced settings; a blue dot marks a changed value.
- **Reset to default:** right-click a single setting to put it back to its factory value; in the prompt field it brings back the start text.
- **Open save folder** (⋯ menu) opens the folder your pictures are saved in.
- **Custom LoRAs** (their own fold-out above Advanced settings ▸ Add): each model keeps its own list, with no limit on the number. **Disable custom LoRAs in PxC** (Other settings) hides them and sends none.
- **Trigger words** (optional): with [ComfyUI-Lora-Manager](https://github.com/willmiao/ComfyUI-Lora-Manager) installed in ComfyUI, a tag icon in a custom LoRA's row lists its trigger words (a word, several or a whole sentence); a click adds one to the prompt. Other settings ▸ LoRA Manager can add them by itself when you pick a LoRA. Without it everything works as before.
- **Start ComfyUI from PxC:** gear window ▸ Other settings ▸ **Start ComfyUI** ▸ **ComfyUI start file** (for the portable ComfyUI `run_nvidia_gpu.bat`), then **Start ComfyUI**, or tick **Start ComfyUI when PxC starts**. Only for ComfyUI on this computer; off by default.
- Window too small or too big? Gear <img src="../readme-images/icons/gear.png" alt="gear" width="20" height="20"> window ▸ **Other settings** ▸ **Interface scale**.

## Shortcuts

The shortcuts work only while the PxC window is active: click into it first.

| Shortcut | Does |
|---|---|
| Ctrl+Enter | Generate |
| Ctrl+Alt+Enter | Stop the run |
| Ctrl+Shift+S | Save image |
| Ctrl+C | Copy canvas (in a text field it copies the text) |
| Q | Open or close the queue |
| L | Open or close the Layout window (while Layout to Image is the function) |
| A | Open or close the Advanced settings |
| C | Open or close the Cut out window |
| Esc | Close the queue or the settings |
