<div>
  <img src="screenshot.png" width="1152" height="690"></img>
</div>


# CivitAI Download Manager v1.1.0
Desktop application for brownsing, downloading and managing Checkpoints, LoRA's and Embedding models from <a href=civitai.com> CivitAI </a> using public REST-API. <br>
[CivitAI API Documentation](https://developer.civitai.com/docs/intro)

The main focus of this project is to make a way to manage and visualize your models, keeping their trigger words and useful descriptions. 
The Civitai API key is **optional**. You can search, recover and download public models without one. For restricted models, add a key in Settings. The app stores it in **Windows Credential Manager** and retries a Civitai request once with the key after an HTTP 401 response.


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

<div>
  <img src="screenshot-downloaded-explorer.png" alt="Downloaded Model Explorer highlighting name search, model type, base model and tag filters, and sort order." width = "600" height="400">
</div>
<br>
- Saves metadata into Sqlite3 database.
- Allows to view downloaded Models.
- Fast loading of models.
- Downloaded Models includes preview images.

### Connect to local ComfyUI

<div>
  <img src="screenshot-connection.png" alt="The Connection button in CivitAI Download Manager opens the view for syncing with ComfyUI workflows."
  width = "580" height = "200">
</div>
<br>
CivitAI Download Manager works with the [CivitAI Manager for ComfyUI](https://github.com/SchallViewer/CivitAI-Manager-ComfyUI-Node) custom nodes. Install them in ComfyUI to sync checkpoints, LoRA stacks, and supported prompt fields with your open workflow.

1. After updating, restart ComfyUI and reload the browser tab. Relaunch Manager with `run_new_style.bat` and open **Connection**.
2. In a ComfyUI browser tab, open a workflow containing **CivitAI Manager - LoRA Stacker** or **CivitAI Manager - Load Checkpoint**. The stacker can also use a directly connected standard checkpoint loader.
3. Type the **ComfyUI port** (default `8188`) or use **−** and **+** to change it by one. Click **Connect** and look for **Connected · In sync**. When several nodes match, select the intended node in ComfyUI.
4. Click a card to open **Model Preview**. Use the square to add or remove a model. The stack accepts LoRA, DoRA, LoCon and LyCORIS. Change versions, rearrange rows or adjust their strengths. **Separate CLIP** unlocks independent strengths. Click **Active** to bypass a LoRA without removing it. Swap a connected checkpoint by choosing a different one.

Scrolling leaves the port, versions and strengths unchanged. Click a version to open its list. Drag a strength from −2 to 2 or use **−** and **+** for 0.05 steps. To go outside that range, type any finite value and press Enter. Use a decimal point. For example, `.4` becomes `0.40`. Update both the node and Manager to sync values outside the drag range.

The connection stays active when you switch Manager views. Click **Disconnect** to work locally. Changes apply to the open workflow. Save it in ComfyUI to keep them.

- The open workflow supplies the initial selection. **Use workflow** discards conflicting local edits. **Send local** applies the pending selection to the current workflow. Review the target before sending.
- If ComfyUI is unavailable, Manager retries automatically. Check the port, browser tab, and node installation. For missing or ambiguous files, check ComfyUI’s model paths and subfolders. LoRAs outside Manager's catalog appear by filename.
- Sync uses a local WebSocket on `127.0.0.1`. It exchanges model paths, stack order, bypass states, strengths and the text of eligible connected prompt fields. It never transfers model files or queues a generation.

### Model Preview and trigger words

**Model Preview** floats above the Connection library and keeps the card layout intact. Use the arrow on its left edge to hide or restore it. Browse showcase images, tags, trigger words and the description, open the model on CivitAI, show its folder or add it to the stack. Model metadata is read-only here.

Connect the stacker's `CLIP` output to **CLIP Text Encode**, then connect its output to **KSampler → positive**. Manager selects a single confirmed positive field automatically. If several fields qualify or the route is unclear, choose a field under **Prompt**. Check the node number before editing an unconfirmed field. Known negative and mixed branches are excluded.

Trigger words found in the selected prompt appear in white on purple. Click a word to append it or click a highlighted word to remove all complete matches. Matching ignores case and treats punctuation literally. Editing the prompt in ComfyUI updates the highlights.

### Detail Panel

<div>
  <img src="screenshot-model-details.png" alt="Model details highlighting the showcase carousel, available versions, trigger words and Copy button, and buttons to open the CivitAI page or local folder." width="600" height="600">
</div>
<br>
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
4. Search for models. If a model requires authentication, add your key in **Settings → Manage API Key**.

### Optional interface

Double-click `run.bat` for the classic interface. From the project folder, run
`.\run.bat --new-style` to use the sidebar, portrait gallery, list view and muted
category labels. When launching from `civitai-manager`, use `python main.py --new-style`.
This choice applies only to the current launch. Both layouts use the same settings
and downloads.
