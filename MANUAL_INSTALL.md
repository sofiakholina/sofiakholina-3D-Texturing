# 3D-Texturing

## Русский

Проверьте [требования и лицензии](README.md#русский). Закройте ComfyUI. Вместо `<instance>` укажите имя своей установки. Не перезаписывайте существующие файлы. Если пакет уже есть, используйте Check.bat.

1. Распакуйте пакеты. В каждой указанной папке должен лежать файл `__init__.py`.

| Файл | Desktop | Portable |
|---|---|---|
| [s_tools](https://codeload.github.com/sofiakholina/sofiakholina-s_tools/zip/a80f6e8bda8f31b69e67d1dbca8243ba8880ab40) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\custom_nodes\s_tools` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes\s_tools` |
| [ComfyUI-UltraTex](https://codeload.github.com/visualbruno/ComfyUI-UltraTex/zip/1f2392308e7d08374cb1c3844afe7e3ee2fadbe0) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\custom_nodes\ComfyUI-UltraTex` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-UltraTex` |

2. В cmd проверьте библиотеки. Для Desktop подставьте имя установки. Для Portable откройте cmd в папке ComfyUI_windows_portable. Выполните только свою команду.

```bat
"%LOCALAPPDATA%\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\.venv\Scripts\python.exe" -s -m pip show trimesh moderngl xatlas scipy
```

```bat
".\python_embeded\python.exe" -s -m pip show trimesh moderngl xatlas scipy
```

Если библиотек нет, замените show на install --only-binary=:all: и оставьте только отсутствующие имена. Для защиты рабочего окружения используйте Install.bat или отдельный экземпляр.

3. Скачайте недостающие файлы в указанные папки. Размеры и SHA-256 приведены в [manifest.json](tools/manifest.json).

| Файл | Desktop | Portable |
|---|---|---|
| [birefnet.safetensors](https://huggingface.co/Comfy-Org/BiRefNet/resolve/884af709e9b795d89dafbf97f29c8d6a2386f5c6/background_removal/birefnet.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\background_removal` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\background_removal` |
| [flux-2-klein-9b_empty_prompt.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/embeddings/flux-2-klein-9b_empty_prompt.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\embeddings` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\embeddings` |
| [flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/vae/ultratex_flux2_vae_fp32.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\vae` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\vae` |
| [FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors](https://huggingface.co/MonsterMMORPG/Wan_GGUF/resolve/fe4537a137f64b8bd73502e50f54e2f57825fed2/FLUX_2_Models/FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors) | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\diffusion_models` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\models\diffusion_models` |

4. Скопируйте workflow, запустите ComfyUI и Check.bat.

| Файл | Desktop | Portable |
|---|---|---|
| 3D-Texturing.json | `C:\Users\<имя пользователя>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\user\default\workflows` | `<папка, куда вы распаковали Portable>\ComfyUI_windows_portable\ComfyUI\user\default\workflows` |


## English

Check the [requirements and licenses](README.md#english). Close ComfyUI. Replace `<instance>` with your installation name. Keep existing files. If a pack already exists, use Check.bat.

1. Extract the packs. Each destination should directly contain `__init__.py`.

| File | Desktop | Portable |
|---|---|---|
| [s_tools](https://codeload.github.com/sofiakholina/sofiakholina-s_tools/zip/a80f6e8bda8f31b69e67d1dbca8243ba8880ab40) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\custom_nodes\s_tools` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes\s_tools` |
| [ComfyUI-UltraTex](https://codeload.github.com/visualbruno/ComfyUI-UltraTex/zip/1f2392308e7d08374cb1c3844afe7e3ee2fadbe0) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\custom_nodes\ComfyUI-UltraTex` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\custom_nodes\ComfyUI-UltraTex` |

2. Check the libraries in cmd. For Desktop substitute the installation name. For Portable open cmd in ComfyUI_windows_portable. Run only the matching command.

```bat
"%LOCALAPPDATA%\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\.venv\Scripts\python.exe" -s -m pip show trimesh moderngl xatlas scipy
```

```bat
".\python_embeded\python.exe" -s -m pip show trimesh moderngl xatlas scipy
```

If packages are missing, replace show with install --only-binary=:all: and keep only missing names. Use Install.bat or a separate instance to protect an existing environment.

3. Download missing files to the folders below. Sizes and SHA-256 are in [manifest.json](tools/manifest.json).

| File | Desktop | Portable |
|---|---|---|
| [birefnet.safetensors](https://huggingface.co/Comfy-Org/BiRefNet/resolve/884af709e9b795d89dafbf97f29c8d6a2386f5c6/background_removal/birefnet.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\background_removal` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\background_removal` |
| [flux-2-klein-9b_empty_prompt.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/embeddings/flux-2-klein-9b_empty_prompt.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\embeddings` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\embeddings` |
| [flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/flux-2-klein-9b_distill_lora_avg_rank_345_bf16.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/loras/ultratex_flux2_klein_9b_albedo_lora_bf16.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\loras` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\loras` |
| [ultratex_flux2_vae_fp32.safetensors](https://huggingface.co/Comfy-Org/UltraTex/resolve/42368baa82740df7888146a94989eb9f566651bd/vae/ultratex_flux2_vae_fp32.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\vae` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\vae` |
| [FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors](https://huggingface.co/MonsterMMORPG/Wan_GGUF/resolve/fe4537a137f64b8bd73502e50f54e2f57825fed2/FLUX_2_Models/FLUX-2-Klein-Base-9b-INT4-ConvRot-HQ.safetensors) | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Shared\models\diffusion_models` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\models\diffusion_models` |

4. Copy the workflow, start ComfyUI and run Check.bat.

| File | Desktop | Portable |
|---|---|---|
| 3D-Texturing.json | `C:\Users\<user name>\AppData\Local\Comfy-Desktop\ComfyUI-Installs\<instance>\ComfyUI\user\default\workflows` | `<folder where you unpacked Portable>\ComfyUI_windows_portable\ComfyUI\user\default\workflows` |
