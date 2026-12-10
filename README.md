# sofiakholina-3D-Texturing

<a name="русский"></a>

**Русский** · [English](#english)

**Текстурирование своей 3D-модели по 1–4 референсам в ComfyUI**

**Видео по этому workflow на [YouTube](https://youtu.be/GSjSto-I4no) и [VK](https://vkvideo.ru/video-226908262_456239142)**

**Workflow для генерации 3D-модели по изображению:** [sofiakholina-3D-Generation](https://github.com/sofiakholina/sofiakholina-3D-Generation).

## Установка

**Только для видеокарт NVIDIA от 6–8 GB VRAM с актуальным драйвером и ComfyUI версии 0.47.1 или новее.**

Свободное место на диске: ComfyUI — около 6 GB, модели — 9,54 GB.

### Автоматически (Windows)

1. Установите ComfyUI: [Comfy Desktop](https://www.comfy.org/download); также подойдёт [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases).
2. [Скачайте этот репозиторий](https://github.com/sofiakholina/sofiakholina-3D-Texturing/archive/refs/heads/main.zip), распакуйте в любую папку. После успешной установки эту папку можно удалить.
3. Откройте нужный ComfyUI и запустите **Install.bat**. Далее установщик задаст вопросы и сделает всё сам.

   Если Windows покажет «Система Windows защитила ваш компьютер» — **Подробнее → Выполнить в любом случае**.

4. Workflow **3D-Texturing** находится в ComfyUI в левой панели **Рабочие процессы** (клавиша W в открытом Comfy).

### Вручную

[Скачайте workflow 3D-Texturing](https://github.com/sofiakholina/sofiakholina-3D-Texturing/blob/main/workflows/3D-Texturing.json) - **кнопка значка загрузки (Download raw file)**

Перетяните файл workflow в открытый ComfyUI и выполните шаги из заметки **START** внутри workflow.

## Если не работает

Откройте нужный ComfyUI, запустите **Install.bat** и следуйте инструкциям. Если проблема осталась, найдите файл `diagnostic_report.txt` рядом с Install.bat или по пути из окна установщика. Проверьте, нет ли в отчёте личных данных, затем отправьте его разработчику в [Telegram](https://t.me/sofiakholina).

## Известные особенности

- Если Windows сообщает об отсутствии VCRUNTIME140.dll или MSVCP140.dll, установите Microsoft Visual C++ Redistributable: https://aka.ms/vc14/vc_redist.x64.exe
- В старом интерфейсе Comfy (не Nodes 2.0) видны служебные настройки Save 3D — их не нужно менять.

## Лицензия

GPL-3.0 (файл LICENSE). Сторонние компоненты и модели — со своими лицензиями. Ноды s_tools — [sofiakholina-s_tools](https://github.com/sofiakholina/sofiakholina-s_tools).

**FLUX Non-Commercial License:** коммерческое использование результатов разрешено с учётом условий лицензии. Коммерческое использование самой модели требует отдельной лицензии. [Условия лицензии FLUX](https://huggingface.co/black-forest-labs/FLUX.2-klein-base-9B/blob/main/LICENSE.md).

---

## English

**Texture your own 3D model from 1–4 reference images in ComfyUI**

**Workflows for generating a 3D model from an image:** [sofiakholina-3D-Generation](https://github.com/sofiakholina/sofiakholina-3D-Generation).

## Install

**Requires an NVIDIA GPU with 6–8 GB VRAM or more and an up-to-date driver, and ComfyUI 0.47.1 or later.**

Free disk space: about 6 GB for ComfyUI and 9.54 GB for the models.

### Automatic (Windows)

1. Install ComfyUI: [Comfy Desktop](https://www.comfy.org/download) or [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases).
2. [Download this repository](https://github.com/sofiakholina/sofiakholina-3D-Texturing/archive/refs/heads/main.zip) and extract it to any folder. You can delete this folder after a successful installation.
3. Open the intended ComfyUI and run **Install.bat**. The installer will ask you a few questions and handle the rest.

   If Windows shows “Windows protected your PC”, select **More info → Run anyway**.

4. Find the **3D-Texturing** workflow in the **Workflows** panel on the left in ComfyUI (press W while Comfy is open).

### Manual

[Download the 3D-Texturing workflow](https://github.com/sofiakholina/sofiakholina-3D-Texturing/blob/main/workflows/3D-Texturing.json) (Download raw file button).

Drag the workflow file into the open ComfyUI window and follow the steps in the **START** note inside the workflow.

## Troubleshooting

Open the intended ComfyUI, run **Install.bat** and follow the instructions. If the issue persists, find `diagnostic_report.txt` next to Install.bat or at the path shown by the installer. Review the report for personal information before sending it to the developer on [Telegram](https://t.me/sofiakholina).

## Known issues

- If Windows reports a missing VCRUNTIME140.dll or MSVCP140.dll, install the Microsoft Visual C++ Redistributable: https://aka.ms/vc14/vc_redist.x64.exe
- The older ComfyUI interface (not Nodes 2.0) shows internal Save 3D settings. Do not change them.

## License

GPL-3.0 (see LICENSE). Third-party components and models have their own licenses. s_tools nodes: [sofiakholina-s_tools](https://github.com/sofiakholina/sofiakholina-s_tools).

**FLUX Non-Commercial License:** outputs may be used commercially subject to the license terms. Commercial use of the model itself requires a separate license. [FLUX license terms](https://huggingface.co/black-forest-labs/FLUX.2-klein-base-9B/blob/main/LICENSE.md).

### Comfy Org workflow templates (MIT)

The workflow retains parts of the [Comfy Org UltraTex template](https://github.com/Comfy-Org/workflow_templates/blob/main/templates/3d_ultratex_texture_3d_model.json).

```
MIT License

Copyright (c) 2023-present Comfy Org

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```
