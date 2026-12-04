# Установка вручную / Manual install

<a name="русский"></a>

**Русский** · [English](#english)

Установите [Comfy Desktop](https://www.comfy.org/download) или [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases). Нужна версия ComfyUI 0.47.1 или новее. Если Portable старее, закройте ComfyUI и запустите `update\update_comfyui_stable.bat` в папке Portable. Снова откройте ComfyUI и проверьте версию. Если нужная версия ещё недоступна, используйте Comfy Desktop с ComfyUI 0.47.1 или новее.

## 1. Скачайте модели по ссылкам

**3D-Texturing** (9,54 GB)

| Файл | Положить в |
|---|---|
| [FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors](https://huggingface.co/MonsterMMORPG/Wan_GGUF/resolve/fe4537a137f64b8bd73502e50f54e2f57825fed2/FLUX_2_Models/FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\diffusion_models`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\diffusion_models` |
| [flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/vae/ultratex_flux2_vae_fp32.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\vae`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\vae` |
| [flux-2-klein-9b_empty_prompt.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/embeddings/flux-2-klein-9b_empty_prompt.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\embeddings`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\embeddings` |
| [birefnet.safetensors](https://huggingface.co/Comfy-Org/BiRefNet/resolve/884af709e9b795d89dafbf97f29c8d6a2386f5c6/background_removal/birefnet.safetensors) | Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\background_removal`<br>Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\background_removal` |

Если модель уже есть в нужной папке, повторно скачивать её не нужно. Если указанной папки нет, создайте её.

## 2. Скачайте ноды

Закройте ComfyUI.

- [s_tools](https://codeload.github.com/sofiakholina/sofiakholina-s_tools/zip/a80f6e8bda8f31b69e67d1dbca8243ba8880ab40): распакуйте архив, назовите папку `s_tools`.
- [ComfyUI-UltraTex](https://codeload.github.com/visualbruno/ComfyUI-UltraTex/zip/1f2392308e7d08374cb1c3844afe7e3ee2fadbe0): распакуйте архив, назовите папку `ComfyUI-UltraTex`.

Обе папки положите в:

- Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI\custom_nodes`
- Portable: `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes`

Если установка Comfy Desktop называется иначе, замените первое `ComfyUI` после `ComfyUI-Installs` на имя своей установки.

**Важно (!): внутри каждой папки нод сразу должен быть набор файлов, в том числе `__init__.py`, а не ещё одна папка.** Если пакет уже установлен, не создавайте вторую копию. Для проверки и безопасного обновления используйте **Check.bat** из скачанного репозитория Texturing.

## 3. Установите библиотеки Python

ComfyUI должен быть закрыт. В Проводнике откройте нужную папку:

- Comfy Desktop: `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI` (ту, где находится `.venv`).
- Portable: `ComfyUI_windows_portable` (ту, где находится `python_embeded`).

В адресной строке Проводника введите `cmd` и нажмите Enter. В открывшееся окно вставьте **одну** команду — для своего ComfyUI — и нажмите Enter.

**Comfy Desktop:**

```bat
.venv\Scripts\python.exe -s -m pip install --only-binary=:all: trimesh moderngl xatlas scipy
```

**Portable:**

```bat
python_embeded\python.exe -s -m pip install --only-binary=:all: trimesh moderngl xatlas scipy
```

Дождитесь окончания установки. Если вы уже используете другие workflow в этом ComfyUI, для безопасной установки недостающих библиотек лучше воспользоваться **Install.bat**.

## 4. Запуск

1. Откройте папку [workflows](workflows) и нажмите на файл `3D-Texturing.json`.
2. Справа над текстом файла нажмите значок скачивания (стрелка вниз, подсказка «Download raw file»).
3. Запустите ComfyUI и перетащите скачанный файл в его окно. Загрузите свою 3D-модель и 1–4 референса.

---

<a name="english"></a>
# Manual install

Install [Comfy Desktop](https://www.comfy.org/download) or [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases). ComfyUI 0.47.1 or later is required. If Portable is older, close ComfyUI and run `update\update_comfyui_stable.bat` in the Portable folder. Start ComfyUI again and check its version. If the required version is not yet available, use Comfy Desktop with ComfyUI 0.47.1 or later.

## 1. Download the models

**3D-Texturing** (9.54 GB)

| File | Put into |
|---|---|
| [FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors](https://huggingface.co/MonsterMMORPG/Wan_GGUF/resolve/fe4537a137f64b8bd73502e50f54e2f57825fed2/FLUX_2_Models/FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\diffusion_models`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\diffusion_models` |
| [flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/vae/ultratex_flux2_vae_fp32.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\vae`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\vae` |
| [flux-2-klein-9b_empty_prompt.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/embeddings/flux-2-klein-9b_empty_prompt.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\embeddings`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\embeddings` |
| [birefnet.safetensors](https://huggingface.co/Comfy-Org/BiRefNet/resolve/884af709e9b795d89dafbf97f29c8d6a2386f5c6/background_removal/birefnet.safetensors) | Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\background_removal`<br>Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\background_removal` |

If a model is already in the correct folder, there is no need to download it again. Create any missing folders.

## 2. Download the nodes

Close ComfyUI.

- [s_tools](https://codeload.github.com/sofiakholina/sofiakholina-s_tools/zip/a80f6e8bda8f31b69e67d1dbca8243ba8880ab40): unzip and name the folder `s_tools`.
- [ComfyUI-UltraTex](https://codeload.github.com/visualbruno/ComfyUI-UltraTex/zip/1f2392308e7d08374cb1c3844afe7e3ee2fadbe0): unzip and name the folder `ComfyUI-UltraTex`.

Put both folders into:

- Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI\custom_nodes`
- Portable: `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes`

If your Comfy Desktop installation has a different name, replace the first `ComfyUI` after `ComfyUI-Installs` with that name.

**Important: the files, including `__init__.py`, must be directly inside each node folder, not in another nested folder.** If a pack is already installed, do not create a second copy. Use **Check.bat** from the downloaded Texturing repository to check and safely update it.

## 3. Install the Python libraries

ComfyUI must be closed. Open the appropriate folder in File Explorer:

- Comfy Desktop: `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\ComfyUI\ComfyUI` (the folder containing `.venv`).
- Portable: `ComfyUI_windows_portable` (the folder containing `python_embeded`).

Type `cmd` into the File Explorer address bar and press Enter. In the window that opens, paste **one** command for your ComfyUI installation and press Enter.

**Comfy Desktop:**

```bat
.venv\Scripts\python.exe -s -m pip install --only-binary=:all: trimesh moderngl xatlas scipy
```

**Portable:**

```bat
python_embeded\python.exe -s -m pip install --only-binary=:all: trimesh moderngl xatlas scipy
```

Wait for the installation to finish. If you already use other workflows in this ComfyUI installation, use **Install.bat** instead to safely install missing libraries.

## 4. Run

1. Open the [workflows](workflows) folder and click `3D-Texturing.json`.
2. Above the file text on the right, click the download icon (down arrow, tooltip "Download raw file").
3. Start ComfyUI and drag the downloaded file into its window. Load your own 3D model and 1–4 reference images.
