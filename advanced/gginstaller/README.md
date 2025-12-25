## build installer

```bash
sudo apt install unzip zip
chmod +x scripts/installer_builder.sh
./scripts/installer_builder.sh
```

## setup RPi

install

```bash
unzip greengrass-assets.zip
cd installer/
chmod +x device-setup.sh
sudo ./device-setup.sh

sudo rm -rf /opt/greengrass-setup/provisioned

sudo systemctl restart ggsetup.service

sudo systemctl status ggsetup.service
```

remove

```bash
sudo service greengrass stop
cd
sudo rm -rf installer
sudo rm -rf greengrass-assets.zip
sudo rm -rf /greengrass
sudo rm -rf /opt/greengrass-setup
```
