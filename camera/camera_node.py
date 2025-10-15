#!/usr/bin/env python3
import os
import cv2
import yaml
import rclpy
from rclpy.node import Node
from typing import Optional
from cv_bridge import CvBridge
from sensor_msgs.msg import Image, CameraInfo
from ament_index_python.packages import get_package_share_directory

package_share_dir = get_package_share_directory('camera')
config_path = os.path.join(package_share_dir, 'config', 'camera.yaml')

class CameraNode(Node):
    def __init__(self):
        super().__init__('camera_node')
        
        # 声明参数
        self.declare_parameter('id', 0)
        self.declare_parameter('camera_info_url', config_path)
        self.declare_parameter('frame_id', 'camera_link')
        self.declare_parameter('fps', 60)
        self.declare_parameter('image_width', -1)
        self.declare_parameter('image_height', -1)
        
        # 获取参数
        id = self.get_parameter('id').value
        camera_info_url = self.get_parameter('camera_info_url').value
        frame_id = self.get_parameter('frame_id').value
        fps = self.get_parameter('fps').value
        self.image_width = self.get_parameter('image_width').value
        self.image_height = self.get_parameter('image_height').value
        
        # 初始化OpenCV桥接
        self.bridge = CvBridge()
        
        # 初始化相机
        self.cap = self.initialize_camera(id, self.image_width, self.image_height)
        if self.cap is None:
            self.get_logger().error('Failed to initialize camera')
            exit()
        
        # 加载相机信息
        self.camera_info = self.load_camera_info(camera_info_url)
        if self.camera_info is not None:
            self.camera_info.header.frame_id = frame_id
        
        # 创建发布者
        self.image_pub = self.create_publisher(Image, 'camera/image_raw', 10)
        self.camera_info_pub = self.create_publisher(CameraInfo, 'camera/camera_info', 10)
        
        # 创建定时器
        timer_period = 1.0 / fps
        self.timer = self.create_timer(timer_period, self.timer_callback)
        
        self.frame_id = frame_id
        self.get_logger().info(f'USB Camera node started with camera {id}')
    
    def initialize_camera(self, usb_id: int, width: int, height: int) -> Optional[cv2.VideoCapture]:
        """初始化USB相机"""
        try:
            cap = cv2.VideoCapture(usb_id)
            
            if not cap.isOpened():
                self.get_logger().error(f'Cannot open camera with ID: {usb_id}')
                return None
            
            # 获取相机参数
            original_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            original_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
            self.get_logger().info(f'Camera found: {original_width}x{original_height}')
            
            # 设置相机参数
            if width > 0:
                self.get_logger().info(f'Setting camera width to: {width}')
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, width)
            else:
                self.image_width = original_width
            
            if height > 0:
                self.get_logger().info(f'Setting camera height to: {height}')
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, height)
            else:
                self.image_height = original_height
            
            # 验证设置
            actual_width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
            actual_height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))

            if actual_width == 0 or actual_height == 0:
                self.get_logger().warning('Failed to set camera parameters, use default parameters instead')
                cap.release()
                cap = cv2.VideoCapture(usb_id)
                cap.set(cv2.CAP_PROP_FRAME_WIDTH, original_width)
                cap.set(cv2.CAP_PROP_FRAME_HEIGHT, original_height)
                self.image_width = original_width
                self.image_height = original_height
            
            return cap
            
        except Exception as e:
            self.get_logger().error(f'Error initializing camera: {str(e)}')
            return None
    
    def load_camera_info(self, camera_info_url: str) -> Optional[CameraInfo]:
        """从YAML文件加载相机信息"""
        try:
            yaml_path = camera_info_url
            
            self.get_logger().info(f'Loading camera info from: {yaml_path}')
            
            with open(yaml_path, 'r') as file:
                calib_data = yaml.safe_load(file)
            
            camera_info = CameraInfo()
            
            # 设置相机信息
            camera_info.width = calib_data['image_width']
            camera_info.height = calib_data['image_height']
            camera_info.distortion_model = calib_data['distortion_model']
            
            # 设置相机矩阵
            cam_matrix = calib_data['camera_matrix']
            camera_info.k = cam_matrix['data']
            
            # 设置畸变系数
            dist_coeffs = calib_data['distortion_coefficients']
            camera_info.d = dist_coeffs['data']
            
            # 设置校正矩阵
            rect_matrix = calib_data['rectification_matrix']
            camera_info.r = rect_matrix['data']
            
            # 设置投影矩阵
            proj_matrix = calib_data['projection_matrix']
            camera_info.p = proj_matrix['data']
            
            self.get_logger().info('Camera info loaded successfully')
            return camera_info
            
        except Exception as e:
            self.get_logger().warning(f'Failed to load camera info')
            # 返回默认的相机信息
            return self.create_default_camera_info()
    
    def create_default_camera_info(self) -> CameraInfo:
        """创建默认的相机信息"""
        camera_info = CameraInfo()
        camera_info.width = self.image_width
        camera_info.height = self.image_height
        camera_info.distortion_model = "plumb_bob"
        
        # 简单的针孔相机模型
        fx = camera_info.width * 0.8  # 估计的焦距
        cx = camera_info.width / 2.0
        cy = camera_info.height / 2.0
        
        camera_info.k = [fx, 0.0, cx, 0.0, fx, cy, 0.0, 0.0, 1.0]
        camera_info.d = [0.0, 0.0, 0.0, 0.0, 0.0]
        camera_info.r = [1.0, 0.0, 0.0, 0.0, 1.0, 0.0, 0.0, 0.0, 1.0]
        camera_info.p = [fx, 0.0, cx, 0.0, 0.0, fx, cy, 0.0, 0.0, 0.0, 1.0, 0.0]
        
        return camera_info
    
    def timer_callback(self):
        """定时器回调函数，获取并发布图像"""
        if self.cap is None:
            exit()
        
        ret, frame = self.cap.read()
        
        if not ret:
            self.get_logger().warning('Failed to capture frame')
            exit()
        
        try:
            # 转换BGR到RGB（ROS使用RGB格式）
            rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            self.image_width, self.image_height = rgb_frame.shape[1], rgb_frame.shape[0]
            
            # 转换为ROS图像消息
            image_msg = self.bridge.cv2_to_imgmsg(rgb_frame, encoding='rgb8')
            image_msg.header.stamp = self.get_clock().now().to_msg()
            image_msg.header.frame_id = self.frame_id
            
            # 发布图像
            self.image_pub.publish(image_msg)
            
            # 发布相机信息
            if self.camera_info is not None:
                self.camera_info.header.stamp = image_msg.header.stamp
                self.camera_info.header.frame_id = self.frame_id
                self.camera_info.width = self.image_width
                self.camera_info.height = self.image_height
                self.camera_info_pub.publish(self.camera_info)
                
        except Exception as e:
            self.get_logger().error(f'Error processing frame: {str(e)}')
    
    def destroy_node(self):
        """清理资源"""
        if self.cap is not None:
            self.cap.release()
        super().destroy_node()

def main(args=None):
    rclpy.init(args=args)
    
    camera_node = CameraNode()
    
    try:
        rclpy.spin(camera_node)
    except KeyboardInterrupt:
        pass
    finally:
        camera_node.destroy_node()

if __name__ == '__main__':
    main()