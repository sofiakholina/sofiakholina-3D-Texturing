# sofiakholina-3D-Texturing

<a name="русский"></a>

**Русский** · [English](#english)

**Текстурирование своей 3D-модели по 1–4 референсам в ComfyUI: 1 workflow + установщик.**

**Workflow для генерации 3D-модели по изображению:** [sofiakholina-3D-Generation](https://github.com/sofiakholina/sofiakholina-3D-Generation).

## Установка

**Только для Windows, видеокарт NVIDIA от 6–8 GB VRAM с актуальным драйвером и ComfyUI версии 0.47.1 или новее.**

Свободное место на диске: ComfyUI — около 6 GB, модели — 9,54 GB.
### Автоматически

1. Установите ComfyUI: [Comfy Desktop](https://www.comfy.org/download), также подойдёт [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases).
2. Скачайте этот репозиторий: зелёная кнопка **Code** вверху страницы → **Download ZIP**, распакуйте в любую папку. После успешной установки эту папку можно удалить (для Check.bat и Uninstall.bat скачайте архив заново).
3. Откройте нужный ComfyUI и запустите **Install.bat**, далее установщик задаст вопросы и сделает всё сам.

   Если Windows покажет «Система Windows защитила ваш компьютер» — **Подробнее → Выполнить в любом случае**.

4. Workflow **3D-Texturing** находится в ComfyUI в левой панели **Рабочие процессы** (клавиша W в открытом Comfy).

**Для удаления** откройте нужный ComfyUI и запустите **Uninstall.bat**.

### Вручную

Выполните шаги из [MANUAL_INSTALL.md](MANUAL_INSTALL.md) (они же — в заметке **START** внутри workflow).

## Если не работает

Откройте нужный ComfyUI, запустите **Check.bat** и следуйте инструкциям. Если проблема осталась, найдите файл `diagnostic_report.txt` рядом с Install.bat или по пути из окна проверки, затем отправьте разработчику в [Telegram](https://t.me/sofiakholina).

## Известные особенности

- Если Windows сообщает об отсутствующей VCRUNTIME140.dll или MSVCP140.dll, установите Microsoft Visual C++ Redistributable: https://aka.ms/vc14/vc_redist.x64.exe
- В старом интерфейсе Comfy (не Nodes 2.0) видны служебные настройки Save 3D — их не нужно менять.

## Лицензия

GPL-3.0 (файл LICENSE). Сторонние компоненты и модели — со своими лицензиями, см. [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). Ноды s_tools — [sofiakholina-s_tools](https://github.com/sofiakholina/sofiakholina-s_tools).

**FLUX Non-Commercial License:** коммерческое использование результатов разрешено с учётом условий лицензии. Коммерческое использование самой модели требует отдельной лицензии. [Условия лицензии FLUX](https://github.com/black-forest-labs/flux2/blob/main/model_licenses/LICENSE-FLUX-NON-COMMERICAL).

---

## English

**Texture your own 3D model from 1–4 photos in ComfyUI. Includes one workflow and an installer.**

**Workflows for generating a 3D model from an image:** [sofiakholina-3D-Generation](https://github.com/sofiakholina/sofiakholina-3D-Generation).

## Install

**Requires Windows, an NVIDIA GPU with 6–8 GB VRAM or more and an up-to-date driver, and ComfyUI 0.47.1 or later.**

Free disk space: about 6 GB for ComfyUI and 9.54 GB for the models. VRAM usage depends on the scene.

### Automatic

1. Install [Comfy Desktop](https://www.comfy.org/download) or [ComfyUI Portable](https://github.com/Comfy-Org/ComfyUI/releases).
2. At the top of this repository, click the green **Code** button and choose **Download ZIP**. Unzip it to any folder. You can delete this folder after a successful installation (download the archive again for Check.bat and Uninstall.bat).
3. Open the intended ComfyUI (close any other instances) and run **Install.bat**. The installer will ask you a few questions and handle the rest.

   If Windows shows “Windows protected your PC”, select **More info → Run anyway**.

4. Find **3D-Texturing** in the **Workflows** panel on the left. Press W while ComfyUI is open to show it.

**To uninstall**, open the intended ComfyUI and run **Uninstall.bat**.

### Manual

Follow [MANUAL_INSTALL.md](MANUAL_INSTALL.md#english). The steps are also in the Russian **START** note inside the workflow.

## Troubleshooting

Open the intended ComfyUI, run **Check.bat** and follow the instructions. If the issue persists, find `diagnostic_report.txt` next to Install.bat or at the path shown by Check, then send it to the developer on [Telegram](https://t.me/sofiakholina).

For more information, see [TROUBLESHOOTING.md](TROUBLESHOOTING.md#english).

## Known issues

- If Windows reports a missing VCRUNTIME140.dll or MSVCP140.dll, install the Microsoft Visual C++ Redistributable: https://aka.ms/vc14/vc_redist.x64.exe
- The older ComfyUI interface shows internal Save 3D settings. Leave them at their defaults.

## License

GPL-3.0 (see LICENSE). Third-party components and models have their own licenses, listed in [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md). s_tools nodes: [sofiakholina-s_tools](https://github.com/sofiakholina/sofiakholina-s_tools).

**FLUX Non-Commercial License:** outputs may be used commercially subject to the license terms. Commercial use of the model itself requires a separate license. [FLUX license terms](https://github.com/black-forest-labs/flux2/blob/main/model_licenses/LICENSE-FLUX-NON-COMMERICAL).
