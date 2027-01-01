<div>
  <img src="screenshot.png" width="735" height="900"></img>
</div>


# CivitAI Download Manager v1.0.0
Desktop application for brownsing, downloading and managing Checkpoints, LoRA's and Embedding models from <a href=civitai.com> CivitAI </a> using public REST-API. <br>
[CivitAI API Documentation](https://developer.civitai.com/docs/intro)

The main focus of this project is to make a way to manage and visualize your models, keeping their trigger words and useful descriptions. 
Everything is saved and being saved locally. The API Key is saved using **Windows Credential Manager**, and is used to interact with the site (Some models requires the user to be logged before downloading). 


## Features

### Search Explorer
- Model browser from CivitAI
- Search results filters: Type of model, Base model, type of sort, Time period and NSFW content
- Search by Model ID

### Download Manager
- Sends model downloads to queue.
- Keeps tracking of download progress.
- Downloads low-res images for model previews locally.
- Adds tags depeding of type of model.
- Edit you Model names.
- Add showcase images for each model.

### Downloaded Model Explorer
- Saves metadata into Sqlite3 database.
- Allows to view downloaded Models.
- Downloaded Models includes preview images.

### Connect to local ComfyUI

1. Launch Manager with `run_new_style.bat` and open **Connection**.
2. In a ComfyUI browser tab, open a workflow containing **CivitAI Manager - LoRA Stacker** or **CivitAI Manager - Load Checkpoint**. The stacker can also use a directly connected standard checkpoint loader.
3. Set **ComfyUI port** to the local server's port (default `8188`) and click **Connect**. Look for **Connected · In sync**. When several nodes match, select the intended node in ComfyUI.
4. Select a downloaded model using the square on its card. Change versions, rearrange LoRAs, or adjust their strengths. **Separate CLIP** unlocks independent strengths. Click **Active** to bypass a LoRA without removing it. Swap a connected checkpoint by choosing a different one.

Use the mouse wheel to scroll the stack without changing versions or strengths. Click a version to open its list. Drag a strength slider, use **−** or **+** for 0.05 steps, or type a value and press Enter. Both strengths use a decimal point. For example, `.4` becomes `0.40` and `-.25` becomes `-0.25`.

The connection stays active when you switch Manager views. Click **Disconnect** to work locally. Changes apply to the open workflow. Save it in ComfyUI to keep them.

- The open workflow supplies the initial selection. **Use workflow** discards conflicting local edits. **Send local** applies the pending selection to the current workflow. Review the target before sending.
- If ComfyUI is unavailable, Manager retries automatically. Check the port, browser tab, and node installation. For missing or ambiguous files, check ComfyUI’s model paths and subfolders. LoRAs outside Manager's catalog appear by filename.
- Sync uses a local WebSocket on `127.0.0.1`. It exchanges model paths, stack order, bypass states, and strengths. It never transfers model files or queues a generation.

### Detail Panel
- Include 5 showcase images by model version. (Available offline)
- Preview Model ID, Creator, Model type tag, Category tag, Basemodel tag.  (Available offline)
- Button to open model details on CivitAI website. (Available offline)
- Preview trigger words (Available offline)
- Preview available versions. (Available offline)
- Model's Description. (Available offline)
- Input text to add custom tag to filename
- Manages downloaded models
- Control of the Model name, FilePath name, Model Showcase Images and Tags


### Download History
- Keeps tracking of every download made. (Saved on local database)
- Saves Title, Model ID, Model version, Date Downloaded, Model size, file status.
- Saves deleted and failed downloads logs.
- Export/Import history data.
- Import history data partly loads downloaded model's metadata such as: Trigger words, Model Version, Model's CivitAI website, description

### Limitations
- Windows-only (tested on Windows 10/11. Not tested in Linux)
- Requires internet connection for API access 
- Large model collections may require significant storage

### How to use?

1. **Download** the release package below or **clone repository**
2. **Extract** to your preferred location
3. **Double-click** `run.bat` to launch
4. **Add your CivitAI API key** in Settings

### Optional interface

Double-click `run.bat` for the classic interface. From the project folder, run
`.\run.bat --new-style` to use the sidebar, portrait gallery, list view and muted
category labels. When launching from `civitai-manager`, use `python main.py --new-style`.
This choice applies only to the current launch. Both layouts use the same settings
and downloads.
