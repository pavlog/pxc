# Install on Windows

[← Back to the README](../README.md)

There are three ways to get PxC. They differ in what you need and in how you [update](update.md) later:

| Way | You need | Update later |
|---|---|---|
| **A. Portable ZIP** (easiest to start) | nothing else: it brings its own Python | copy the new portable ZIP over it |
| **B. ZIP and setup** | Python 3.10 or newer (the setup offers to install it) | copy the new ZIP over it |
| **C. git and setup** (recommended, easy updates) | Python 3.10 or newer and [Git](https://git-scm.com/downloads/win) | one button: **Update now** |

> [!IMPORTANT]
> **PxC needs the add-on (custom node pack) [ComfyUI-KJNodes](https://github.com/kijai/ComfyUI-KJNodes) in ComfyUI, and “Download missing files” does not install it.** [ComfyUI Easy Install](https://github.com/Tavris1/ComfyUI-Easy-Install) already includes it. If you already have another ComfyUI, install the add-on from the ComfyUI Manager on the computer that runs ComfyUI, then restart ComfyUI.

First install [PhotoCraft](https://github.com/storytold/photocraft/releases) 0.23.1 or newer and [ComfyUI](https://github.com/comfyanonymous/ComfyUI#installing) 0.50 or newer, if you don't have them yet.

1. **Get PxC**, one of:
   - **A. Portable:** download `pxc-<version>-windows-portable.zip` from the newest release on the **Releases** page of this repository (right side of the page) and unpack it to a folder you keep. Skip step 2. Settings stay in the folder `data` beside it, so you can move or copy the whole folder. The ZIP is not signed, so Windows SmartScreen may ask once (More info ▸ Run anyway).
   - **B. ZIP:** click **Code ▸ Download ZIP** (green button on the repository's main page) and unpack it to a folder you keep, for example `C:\programs\pxc`.
   - **C. git:** open a terminal in the folder where PxC should go and run `git clone https://github.com/phil-haderer/pxc.git`.
2. **Set up** (only B and C): double-click **`setup-windows.bat`** in the PxC folder. It sets everything up and puts **PxC** on your desktop; it finds `photocraft.exe` itself and asks once if it can't. No Python yet? It offers to install Python 3.13 with one key press. Otherwise it opens the download page: install Python 3.13 with the default options, then run `setup-windows.bat` again.
3. **Start**: start ComfyUI, close PhotoCraft if it is open, then double-click **PxC** on your desktop (portable: **`Start PxC.bat`** in the folder `PxC`). PhotoCraft opens and the PxC window appears next to it. The portable version finds PhotoCraft by itself; if it can't, it asks once for `photocraft.exe` and remembers it.
4. **Get a model**: in the PxC window click the gear <img src="../readme-images/icons/gear.png" alt="gear" width="20" height="20"> ▸ pick a model ▸ **Download missing files**, then restart ComfyUI (it reads its model folders only when it starts). **Starter pack we recommend:** **Qwen Image 2.1** for editing (Fill, Remove, Expand, Edit, Upscale) and **MOSS Image** for Text to Image, about 30 GB together. **Flux 3 Klein** and **Ideogram 4.6** need a free Hugging Face account: first log in and accept the licence on the model page ([Flux 3](https://huggingface.co/black-forest-labs/flux-3-image-klein-comfy), [Ideogram 4.6](https://huggingface.co/ideogram-ai/Ideogram-4.6-dev-Comfy)), then click **Download missing files**. PxC loads the open files itself and opens the two protected ones in your browser; save those in the folder PxC names. You can also download the files by hand: see [Model downloads](model-downloads.md).
5. **Generate**: pick a function and a model, type a prompt and press **Generate** (Ctrl+Enter). The status line at the bottom tells you what is happening.
