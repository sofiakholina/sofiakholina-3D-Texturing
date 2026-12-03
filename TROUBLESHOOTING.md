# 3D-Texturing

## Русский

- Откройте только нужный ComfyUI, дождитесь загрузки и запустите Check.bat обычным двойным щелчком. Сверьте путь и версию. Для обращения за помощью проверьте личные данные в diagnostic_report.txt.
- E06 или отсутствующие ноды. Перезапустите ComfyUI и обновите страницу. Не ставьте вторую копию s_tools. Install.bat предложит резервную копию и обновление неизменённого пакета Generation. При конфликте используйте отдельный экземпляр. Резервная копия лежит в sofiakholina_backup у выбранного ComfyUI.
- E08. Проверьте интернет, свободное место и папку модели. Повторите Check.bat для докачки. При неверном SHA-256 загрузка начнётся заново. Существующий подозрительный файл переместите в резервную папку.
- E09. Сохраните свой workflow под другим именем, затем повторите Install.bat.
- CUDA или нехватка памяти. Закройте другие GPU-приложения. Проверьте драйвер NVIDIA и рекомендации отчёта. Не заменяйте PyTorch в рабочем окружении вслепую.

## English

- Open only the intended ComfyUI, wait for startup and double-click Check.bat normally. Confirm the path and version. Review diagnostic_report.txt for personal information before sharing it.
- E06 or missing nodes. Restart ComfyUI and refresh the page. Avoid a second s_tools copy. Install.bat offers to back up and update the unchanged Generation pack. Use a separate instance for conflicts. Backups are under sofiakholina_backup in the selected ComfyUI.
- E08. Check connectivity, disk space and the model folder. Run Check.bat again to resume. A SHA-256 mismatch restarts the download. Move a suspect existing file to a backup folder.
- E09. Rename your workflow and repeat Install.bat.
- CUDA or low memory. Close other GPU applications. Check the NVIDIA driver and report recommendations. Avoid replacing PyTorch blindly in a working environment.
