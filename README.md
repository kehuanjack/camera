# 相机标定

- Ubuntu 22.04
- ROS2 Humble
- [在线生成标定板](https://calib.io/pages/camera-calibration-pattern-generator)

## 1. 安装相机标定包

```bash
sudo apt install ros-$ROS_DISTRO-camera-calibration
```

## 2. 启用相机节点

1. 创建工作空间

    ```bash
    mkdir -p ~/camera_ws/src
    cd ~/camera_ws/src
    # 克隆相机包
    git clone https://github.com/kehuanjack/camera.git
    ```

2. 编译工作空间

    ```bash
    cd ../
    colcon build
    source install/setup.bash
    ```

3. 查看可用相机设备

    ```bash
    ls /dev/video*
    ```

4. 启动相机节点

    ```bash
    # 这里以打开 /dev/video0 为例，所以 id 为 0
    # 使用 camera_info_url:=$CAMERA_INFO_PATH 可指定相机参数的 yaml 文件路径
    # 发布 /camera/image_raw 图像话题和 /camera/camera_info 相机信息话题
    ros2 run camera camera_node \
    --ros-args \
    -p image_width:=640 \
    -p image_height:=480 \
    -p fps:=60 \
    -p id:=0
    ```

## 3. 启用相机标定节点（打开GUI界面）

```bash
# 使用棋盘格标定板，需将 size 和 square 改成实际的棋盘格尺寸和方块边长
ros2 run camera_calibration cameracalibrator \
--size 8x5 \
--square 0.028 \
--no-service-check \
--ros-args \
--remap /image:=/camera/image_raw
```

## 4. 标定步骤

1. 相机不动标定板动，或相机动标定板不动

2. 使标定板充满整个相机画面，上下左右远近

3. CRLIBRATE 按钮亮起时，代表有足够的数据进行标定，按下 CRLIBRATE 按下，此时界面无法操作

4. 点击 SAVE 保存，得到标定相机的压缩文件

5. 将压缩文件里的 ost.yaml 相机参数文件解压到当前目录

    ```bash
    tar -zxvf /tmp/calibrationdata.tar.gz ost.yaml
    ```

6. 此时可以重启相机节点，并使用新的相机参数文件

    ```bash
    ros2 run camera camera_node \
    --ros-args \
    -p image_width:=640 \
    -p image_height:=480 \
    -p fps:=60 \
    -p id:=0 \
    -p camera_info_url:=$(pwd)/ost.yaml
    ```

    ```bash
    # 映射 /camera/image_raw 话题到 /stereo/left/image_rect_color 话题
    # 映射 /camera/camera_info 话题到 /stereo/left/camera_info 话题
    ros2 run camera camera_node \
    --ros-args \
    -p image_width:=640 \
    -p image_height:=480 \
    -p fps:=60 \
    -p id:=0 \
    -p camera_info_url:=$(pwd)/ost.yaml \
    -r /camera/image_raw:=/stereo/left/image_rect_color \
    -r /camera/camera_info:=/stereo/left/camera_info
    ```