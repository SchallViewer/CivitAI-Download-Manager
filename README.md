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
- Fast loading of models.
- Downloaded Models includes preview images.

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
