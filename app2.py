#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于Gradio的AI图像生成界面
专注于图像生成功能 - 每个功能都生成4张样例
"""

import gradio as gr
import base64
import requests
import os
import time
import mimetypes
from datetime import datetime
from openai import OpenAI
from PIL import Image
import tempfile
import io

# 设置临时目录环境变量
temp_dir = os.path.join(os.getcwd(), "temp")
os.makedirs(temp_dir, exist_ok=True)
os.environ["GRADIO_TEMP_DIR"] = temp_dir
os.environ["TMPDIR"] = temp_dir

# 配置OpenAI客户端
client = OpenAI(
    base_url="https://ai.gitee.com/v1",
    api_key="OW3QNA4MDDPIAFSMGHCINYRRRKI6DJZ8B0CYGMHL",
    default_headers={"X-Failover-Enabled": "true"},
)

# API配置
API_TOKEN = "OW3QNA4MDDPIAFSMGHCINYRRRKI6DJZ8B0CYGMHL"
STYLE_MIGRATION_URL = "https://ai.gitee.com/v1/images/style-migration"
INPAINTING_URL = "https://ai.gitee.com/v1/images/edits"

# 创建输出目录
os.makedirs("outputs", exist_ok=True)
os.makedirs("outputs/images", exist_ok=True)
os.makedirs("outputs/style_transfer", exist_ok=True)
os.makedirs("outputs/reference", exist_ok=True)
os.makedirs("outputs/inpainting", exist_ok=True)

def encode_image_to_base64(image_path):
    """将图像文件编码为base64字符串"""
    with open(image_path, "rb") as image_file:
        return base64.b64encode(image_file.read()).decode('utf-8')

class ImageGenerator:
    """图像生成类"""
    
    @staticmethod
    def generate_multiple_images(prompt, model="Kolors", size="1024x1024", num_steps=25, guidance_scale=7.5):
        """生成四张不同的图像"""
        try:
            if not prompt.strip():
                return None, None, None, None, "请输入图像描述文本"
            
            print(f"🎨 开始生成4张图像: {prompt}")
            
            images = []
            filenames = []
            
            # 生成4张图像
            for batch in range(4):
                try:
                    response = client.images.generate(
                        prompt=prompt,
                        model=model,
                        size=size,
                        extra_body={
                            "num_inference_steps": num_steps,
                            "guidance_scale": guidance_scale,
                        },
                    )
                    
                    # 处理返回的图像
                    for i, image_data in enumerate(response.data):
                        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                        
                        if image_data.url:
                            # 从URL下载图像
                            ext = image_data.url.split('.')[-1].split('?')[0] or "jpg"
                            filename = f"outputs/images/{model}_{timestamp}_batch{batch}_{i}.{ext}"
                            
                            img_response = requests.get(image_data.url, timeout=30)
                            img_response.raise_for_status()
                            
                            with open(filename, "wb") as f:
                                f.write(img_response.content)
                            
                            images.append(filename)
                            filenames.append(filename)
                            
                        elif image_data.b64_json:
                            # 解码base64图像
                            image_bytes = base64.b64decode(image_data.b64_json)
                            filename = f"outputs/images/{model}_{timestamp}_batch{batch}_{i}.jpg"
                            
                            with open(filename, "wb") as f:
                                f.write(image_bytes)
                            
                            images.append(filename)
                            filenames.append(filename)
                        
                        # 只取每批次的第一张图
                        if len(images) == batch + 1:
                            break
                    
                    time.sleep(0.5)  # 避免请求过快
                    
                except Exception as e:
                    print(f"批次 {batch} 生成失败: {str(e)}")
                    images.append(None)
                    filenames.append(f"批次 {batch} 失败: {str(e)}")
            
            # 确保返回4个图像结果
            while len(images) < 4:
                images.append(None)
                filenames.append("生成失败")
            
            success_count = sum(1 for img in images if img is not None)
            info_msg = f"✅ 成功生成 {success_count}/4 张图像\n"
            info_msg += f"🎨 模型: {model}\n📏 尺寸: {size}\n⚙️ 推理步数: {num_steps}\n🎯 引导强度: {guidance_scale}\n\n"
            
            for i, filename in enumerate(filenames):
                if images[i] is not None:
                    info_msg += f"📁 图像 {i+1}: {filename}\n"
                else:
                    info_msg += f"❌ 图像 {i+1}: {filename}\n"
            
            return images[0], images[1], images[2], images[3], info_msg
            
        except Exception as e:
            error_msg = f"❌ 图像生成失败: {str(e)}"
            print(error_msg)
            return None, None, None, None, error_msg
    
    @staticmethod
    def style_transfer(content_image, style_image, prompt, model="Kolors", size="1024x1024", 
                      num_steps=25, guidance_scale=6, strength=0.6, scale=0.5):
        """风格迁移功能 - 生成4张图像"""
        try:
            if content_image is None or style_image is None:
                return None, None, None, None, "请上传内容图像和风格图像"
            
            print(f"🎨 开始风格迁移生成4张图像: {prompt}")
            
            images = []
            filenames = []
            
            # 生成4张风格迁移图像
            for batch in range(4):
                try:
                    # 保存上传的图像
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    content_path = f"temp/content_{timestamp}_{batch}.jpg"
                    style_path = f"temp/style_{timestamp}_{batch}.jpg"
                    
                    content_image.save(content_path)
                    style_image.save(style_path)
                    
                    # 使用标准requests发送multipart请求
                    files_dict = {
                        'image': (os.path.basename(content_path), open(content_path, 'rb'), 'image/jpeg'),
                        'style_image': (os.path.basename(style_path), open(style_path, 'rb'), 'image/jpeg'),
                        'prompt': (None, prompt),
                        'model': (None, model),
                        'size': (None, size),
                        'steps': (None, str(num_steps)),
                        'guidance_scale': (None, str(guidance_scale)),
                        'strength': (None, str(strength)),
                        'scale': (None, str(scale))
                    }
                    
                    headers = {
                        "X-Failover-Enabled": "true",
                        "Authorization": f"Bearer {API_TOKEN}"
                    }
                    
                    response = requests.post(STYLE_MIGRATION_URL, headers=headers, files=files_dict)
                    
                    # 关闭文件句柄
                    for key, value in files_dict.items():
                        if hasattr(value[1], 'close'):
                            value[1].close()
                    
                    if response.status_code == 200:
                        output = response.json()
                        
                        # 处理返回的图像
                        for i, image_data in enumerate(output["data"]):
                            if "url" in image_data:
                                ext = image_data["url"].split('.')[-1].split('?')[0] or "jpg"
                                filename = f"outputs/style_transfer/style_transfer_{timestamp}_batch{batch}_{i}.{ext}"
                                
                                img_response = requests.get(image_data["url"], timeout=30)
                                img_response.raise_for_status()
                                
                                with open(filename, "wb") as f:
                                    f.write(img_response.content)
                                
                                images.append(filename)
                                filenames.append(filename)
                                break  # 每批次只取第一张
                            
                            elif "b64_json" in image_data:
                                image_bytes = base64.b64decode(image_data["b64_json"])
                                filename = f"outputs/style_transfer/style_transfer_{timestamp}_batch{batch}_{i}.jpg"
                                
                                with open(filename, "wb") as f:
                                    f.write(image_bytes)
                                
                                images.append(filename)
                                filenames.append(filename)
                                break
                    else:
                        images.append(None)
                        filenames.append(f"批次 {batch} 失败: {response.status_code}")
                    
                    time.sleep(0.5)  # 避免请求过快
                    
                except Exception as e:
                    print(f"风格迁移批次 {batch} 失败: {str(e)}")
                    images.append(None)
                    filenames.append(f"批次 {batch} 失败: {str(e)}")
            
            # 确保返回4个结果
            while len(images) < 4:
                images.append(None)
                filenames.append("生成失败")
            
            success_count = sum(1 for img in images if img is not None)
            info_msg = f"✅ 风格迁移成功生成 {success_count}/4 张图像\n"
            info_msg += f"🎨 模型: {model}\n📏 尺寸: {size}\n⚙️ 推理步数: {num_steps}\n🎯 引导强度: {guidance_scale}\n\n"
            
            for i, filename in enumerate(filenames):
                if images[i] is not None:
                    info_msg += f"📁 图像 {i+1}: {filename}\n"
                else:
                    info_msg += f"❌ 图像 {i+1}: {filename}\n"
            
            return images[0], images[1], images[2], images[3], info_msg
            
        except Exception as e:
            error_msg = f"❌ 风格迁移失败: {str(e)}"
            print(error_msg)
            return None, None, None, None, error_msg
    
    @staticmethod
    def reference_generation(reference_image, prompt, model="Kolors", size="1024x1024", 
                           num_steps=25, guidance_scale=6):
        """垫图功能（参考图像生成）- 生成4张图像"""
        try:
            if reference_image is None:
                return None, None, None, None, "请上传参考图像"
            
            print(f"🎨 开始垫图生成4张图像: {prompt}")
            
            images = []
            filenames = []
            
            # 将PIL图像转换为base64
            buffer = io.BytesIO()
            reference_image.save(buffer, format='JPEG')
            image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
            # 生成4张垫图
            for batch in range(4):
                try:
                    response = client.images.generate(
                        extra_body={
                            "image": image_base64,
                            "height": int(size.split('x')[1]),
                            "steps": num_steps,
                            "guidance_scale": guidance_scale,
                        },
                        prompt=prompt,
                        model=model,
                        size=size,
                    )
                    
                    # 处理返回的图像
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    for i, image_data in enumerate(response.data):
                        if image_data.url:
                            ext = image_data.url.split('.')[-1].split('?')[0] or "jpg"
                            filename = f"outputs/reference/reference_{timestamp}_batch{batch}_{i}.{ext}"
                            
                            img_response = requests.get(image_data.url, timeout=30)
                            img_response.raise_for_status()
                            
                            with open(filename, "wb") as f:
                                f.write(img_response.content)
                            
                            images.append(filename)
                            filenames.append(filename)
                            break  # 每批次只取第一张
                            
                        elif image_data.b64_json:
                            image_bytes = base64.b64decode(image_data.b64_json)
                            filename = f"outputs/reference/reference_{timestamp}_batch{batch}_{i}.jpg"
                            
                            with open(filename, "wb") as f:
                                f.write(image_bytes)
                            
                            images.append(filename)
                            filenames.append(filename)
                            break
                    
                    time.sleep(0.5)  # 避免请求过快
                    
                except Exception as e:
                    print(f"垫图生成批次 {batch} 失败: {str(e)}")
                    images.append(None)
                    filenames.append(f"批次 {batch} 失败: {str(e)}")
            
            # 确保返回4个结果
            while len(images) < 4:
                images.append(None)
                filenames.append("生成失败")
            
            success_count = sum(1 for img in images if img is not None)
            info_msg = f"✅ 垫图生成成功 {success_count}/4 张图像\n"
            info_msg += f"🎨 模型: {model}\n📏 尺寸: {size}\n⚙️ 推理步数: {num_steps}\n🎯 引导强度: {guidance_scale}\n\n"
            
            for i, filename in enumerate(filenames):
                if images[i] is not None:
                    info_msg += f"📁 图像 {i+1}: {filename}\n"
                else:
                    info_msg += f"❌ 图像 {i+1}: {filename}\n"
            
            return images[0], images[1], images[2], images[3], info_msg
            
        except Exception as e:
            error_msg = f"❌ 垫图生成失败: {str(e)}"
            print(error_msg)
            return None, None, None, None, error_msg
    
    @staticmethod
    def inpainting(image, mask, prompt, model="Kolors", size="1024x1024", 
                  num_steps=25, guidance_scale=6):
        """局部重绘功能 - 生成4张图像"""
        try:
            if image is None or mask is None:
                return None, None, None, None, "请上传原图和遮罩图"
            
            print(f"🎨 开始局部重绘生成4张图像: {prompt}")
            
            images = []
            filenames = []
            
            # 生成4张重绘图像
            for batch in range(4):
                try:
                    # 保存上传的图像
                    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
                    image_path = f"temp/inpaint_image_{timestamp}_{batch}.png"
                    mask_path = f"temp/inpaint_mask_{timestamp}_{batch}.png"
                    
                    image.save(image_path)
                    mask.save(mask_path)
                    
                    # 使用标准requests发送multipart请求
                    files_dict = {
                        'image': (os.path.basename(image_path), open(image_path, 'rb'), 'image/png'),
                        'mask': (os.path.basename(mask_path), open(mask_path, 'rb'), 'image/png'),
                        'prompt': (None, prompt),
                        'model': (None, model),
                        'size': (None, size),
                        'steps': (None, str(num_steps)),
                        'guidance_scale': (None, str(guidance_scale))
                    }
                    
                    headers = {
                        "X-Failover-Enabled": "true",
                        "Authorization": f"Bearer {API_TOKEN}"
                    }
                    
                    response = requests.post(INPAINTING_URL, headers=headers, files=files_dict)
                    
                    # 关闭文件句柄
                    for key, value in files_dict.items():
                        if hasattr(value[1], 'close'):
                            value[1].close()
                    
                    if response.status_code == 200:
                        output = response.json()
                        
                        # 处理返回的图像
                        for i, image_data in enumerate(output["data"]):
                            if "url" in image_data:
                                ext = image_data["url"].split('.')[-1].split('?')[0] or "jpg"
                                filename = f"outputs/inpainting/inpaint_{timestamp}_batch{batch}_{i}.{ext}"
                                
                                img_response = requests.get(image_data["url"], timeout=30)
                                img_response.raise_for_status()
                                
                                with open(filename, "wb") as f:
                                    f.write(img_response.content)
                                
                                images.append(filename)
                                filenames.append(filename)
                                break  # 每批次只取第一张
                                
                            elif "b64_json" in image_data:
                                image_bytes = base64.b64decode(image_data["b64_json"])
                                filename = f"outputs/inpainting/inpaint_{timestamp}_batch{batch}_{i}.jpg"
                                
                                with open(filename, "wb") as f:
                                    f.write(image_bytes)
                                
                                images.append(filename)
                                filenames.append(filename)
                                break
                    else:
                        images.append(None)
                        filenames.append(f"批次 {batch} 失败: {response.status_code}")
                    
                    time.sleep(0.5)  # 避免请求过快
                    
                except Exception as e:
                    print(f"局部重绘批次 {batch} 失败: {str(e)}")
                    images.append(None)
                    filenames.append(f"批次 {batch} 失败: {str(e)}")
            
            # 确保返回4个结果
            while len(images) < 4:
                images.append(None)
                filenames.append("生成失败")
            
            success_count = sum(1 for img in images if img is not None)
            info_msg = f"✅ 局部重绘成功生成 {success_count}/4 张图像\n"
            info_msg += f"🎨 模型: {model}\n📏 尺寸: {size}\n⚙️ 推理步数: {num_steps}\n🎯 引导强度: {guidance_scale}\n\n"
            
            for i, filename in enumerate(filenames):
                if images[i] is not None:
                    info_msg += f"📁 图像 {i+1}: {filename}\n"
                else:
                    info_msg += f"❌ 图像 {i+1}: {filename}\n"
            
            return images[0], images[1], images[2], images[3], info_msg
            
        except Exception as e:
            error_msg = f"❌ 局部重绘失败: {str(e)}"
            print(error_msg)
            return None, None, None, None, error_msg
    
    @staticmethod
    def analyze_image(image):
        """简单的图像分析功能"""
        try:
            if image is None:
                return "请上传图像文件"
            
            # 获取图像信息
            if isinstance(image, str):
                img = Image.open(image)
            else:
                img = image
            
            # 计算文件大小
            if isinstance(image, str):
                file_size = os.path.getsize(image)
            else:
                # 对于PIL图像，估算大小
                file_size = len(img.tobytes())
            
            info = {
                "尺寸": f"{img.size[0]} x {img.size[1]}",
                "模式": img.mode,
                "格式": getattr(img, 'format', 'Unknown'),
                "文件大小": f"{file_size / 1024:.2f} KB"
            }
            
            result = "📊 图像分析结果:\n"
            for key, value in info.items():
                result += f"• {key}: {value}\n"
            
            # 添加一些基本统计
            result += f"\n📈 像素总数: {img.size[0] * img.size[1]:,}"
            result += f"\n📐 宽高比: {img.size[0]/img.size[1]:.2f}:1"
            
            return result
            
        except Exception as e:
            return f"❌ 图像分析失败: {str(e)}"

# 创建Gradio界面
def create_interface():
    """创建Gradio界面"""
    
    with gr.Blocks(
        title="🎨 AI图像生成平台",
        theme=gr.themes.Soft(),
        css="""
        .gradio-container {
            max-width: 1800px !important;
        }
        .generate-btn {
            background: linear-gradient(45deg, #667eea 0%, #764ba2 100%);
            border: none;
            color: white;
        }
        """
    ) as app:
        
        gr.Markdown("""
        # 🎨 AI图像生成平台
        
        使用先进的AI模型生成高质量图像，支持多种参数调节和风格控制
        **每个功能都会生成4张样例图像供您选择**
        
        ---
        """)
        
        with gr.Tabs():
            
            # 图像生成标签页（生成4张图）
            with gr.Tab("🖼️ 图像生成（4张）"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 生成参数")
                        
                        prompt_input = gr.Textbox(
                            label="图像描述 (Prompt)",
                            placeholder="例如: 一只白猫坐在桌子上",
                            lines=4,
                            max_lines=6
                        )
                        
                        with gr.Row():
                            model_select = gr.Dropdown(
                                choices=["Kolors"],
                                value="Kolors",
                                label="🎨 选择模型"
                            )
                            size_select = gr.Dropdown(
                                choices=["512x512", "1024x1024", "1024x1792", "1792x1024"],
                                value="1024x1024",
                                label="📏 图像尺寸"
                            )
                        
                        with gr.Row():
                            steps_slider = gr.Slider(
                                minimum=10,
                                maximum=50,
                                value=25,
                                step=1,
                                label="⚙️ 推理步数 (Steps)"
                            )
                            guidance_slider = gr.Slider(
                                minimum=1.0,
                                maximum=20.0,
                                value=7.5,
                                step=0.5,
                                label="🎯 引导强度 (CFG Scale)"
                            )
                        
                        generate_btn = gr.Button(
                            "🎨 生成4张图像", 
                            variant="primary", 
                            size="lg",
                            elem_classes="generate-btn"
                        )
                        
                        # 生成历史
                        gr.Markdown("### 📊 生成信息")
                        output_info = gr.Textbox(
                            label="详细信息",
                            lines=10,
                            max_lines=15
                        )
                    
                    with gr.Column(scale=2):
                        gr.Markdown("### 🖼️ 生成结果")
                        with gr.Row():
                            output_image1 = gr.Image(
                                label="图像 1",
                                type="filepath",
                                height=300
                            )
                            output_image2 = gr.Image(
                                label="图像 2",
                                type="filepath",
                                height=300
                            )
                        with gr.Row():
                            output_image3 = gr.Image(
                                label="图像 3",
                                type="filepath",
                                height=300
                            )
                            output_image4 = gr.Image(
                                label="图像 4",
                                type="filepath",
                                height=300
                            )
                
                generate_btn.click(
                    ImageGenerator.generate_multiple_images,
                    inputs=[prompt_input, model_select, size_select, steps_slider, guidance_slider],
                    outputs=[output_image1, output_image2, output_image3, output_image4, output_info]
                )
            
            # 风格迁移标签页
            with gr.Tab("🎭 风格迁移（4张）"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 风格迁移参数")
                        
                        style_prompt = gr.Textbox(
                            label="描述文本",
                            placeholder="描述你想要的风格效果",
                            lines=3
                        )
                        
                        with gr.Row():
                            content_image = gr.Image(
                                label="内容图像",
                                type="pil",
                                height=200
                            )
                            style_image = gr.Image(
                                label="风格图像",
                                type="pil",
                                height=200
                            )
                        
                        with gr.Row():
                            style_steps = gr.Slider(10, 50, 25, step=1, label="推理步数")
                            style_guidance = gr.Slider(1.0, 20.0, 6.0, step=0.5, label="引导强度")
                        
                        with gr.Row():
                            style_strength = gr.Slider(0.1, 1.0, 0.6, step=0.1, label="风格强度")
                            style_scale = gr.Slider(0.1, 1.0, 0.5, step=0.1, label="缩放比例")
                        
                        style_btn = gr.Button("🎭 开始风格迁移（4张）", variant="primary")
                    
                    with gr.Column(scale=2):
                        gr.Markdown("### 🖼️ 风格迁移结果（4张）")
                        with gr.Row():
                            style_output1 = gr.Image(label="风格图像 1", height=300)
                            style_output2 = gr.Image(label="风格图像 2", height=300)
                        with gr.Row():
                            style_output3 = gr.Image(label="风格图像 3", height=300)
                            style_output4 = gr.Image(label="风格图像 4", height=300)
                        style_info = gr.Textbox(label="处理信息", lines=8)
                
                style_btn.click(
                    ImageGenerator.style_transfer,
                    inputs=[content_image, style_image, style_prompt, model_select, size_select, 
                           style_steps, style_guidance, style_strength, style_scale],
                    outputs=[style_output1, style_output2, style_output3, style_output4, style_info]
                )
            
            # 垫图标签页
            with gr.Tab("🖼️ 垫图生成（4张）"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 垫图参数")
                        
                        ref_prompt = gr.Textbox(
                            label="生成描述",
                            placeholder="生成相似风格的图像",
                            lines=3
                        )
                        
                        ref_image = gr.Image(
                            label="参考图像",
                            type="pil",
                            height=300
                        )
                        
                        with gr.Row():
                            ref_steps = gr.Slider(10, 50, 25, step=1, label="推理步数")
                            ref_guidance = gr.Slider(1.0, 20.0, 6.0, step=0.5, label="引导强度")
                        
                        ref_btn = gr.Button("🖼️ 开始垫图生成（4张）", variant="primary")
                    
                    with gr.Column(scale=2):
                        gr.Markdown("### 🖼️ 垫图结果（4张）")
                        with gr.Row():
                            ref_output1 = gr.Image(label="垫图图像 1", height=300)
                            ref_output2 = gr.Image(label="垫图图像 2", height=300)
                        with gr.Row():
                            ref_output3 = gr.Image(label="垫图图像 3", height=300)
                            ref_output4 = gr.Image(label="垫图图像 4", height=300)
                        ref_info = gr.Textbox(label="处理信息", lines=8)
                
                ref_btn.click(
                    ImageGenerator.reference_generation,
                    inputs=[ref_image, ref_prompt, model_select, size_select, ref_steps, ref_guidance],
                    outputs=[ref_output1, ref_output2, ref_output3, ref_output4, ref_info]
                )
            
            # 局部重绘标签页
            with gr.Tab("✏️ 局部重绘（4张）"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 重绘参数")
                        
                        inpaint_prompt = gr.Textbox(
                            label="重绘描述",
                            placeholder="阳光明媚的室内休息区，设有一个饲养火烈鸟的游泳池",
                            lines=3
                        )
                        
                        with gr.Row():
                            inpaint_image = gr.Image(
                                label="原始图像",
                                type="pil",
                                height=200
                            )
                            inpaint_mask = gr.Image(
                                label="遮罩图像",
                                type="pil",
                                height=200
                            )
                        
                        with gr.Row():
                            inpaint_steps = gr.Slider(10, 50, 25, step=1, label="推理步数")
                            inpaint_guidance = gr.Slider(1.0, 20.0, 6.0, step=0.5, label="引导强度")
                        
                        inpaint_btn = gr.Button("✏️ 开始局部重绘（4张）", variant="primary")
                    
                    with gr.Column(scale=2):
                        gr.Markdown("### 🖼️ 重绘结果（4张）")
                        with gr.Row():
                            inpaint_output1 = gr.Image(label="重绘图像 1", height=300)
                            inpaint_output2 = gr.Image(label="重绘图像 2", height=300)
                        with gr.Row():
                            inpaint_output3 = gr.Image(label="重绘图像 3", height=300)
                            inpaint_output4 = gr.Image(label="重绘图像 4", height=300)
                        inpaint_info = gr.Textbox(label="处理信息", lines=8)
                
                inpaint_btn.click(
                    ImageGenerator.inpainting,
                    inputs=[inpaint_image, inpaint_mask, inpaint_prompt, model_select, size_select, 
                           inpaint_steps, inpaint_guidance],
                    outputs=[inpaint_output1, inpaint_output2, inpaint_output3, inpaint_output4, inpaint_info]
                )
            
            # 图像分析标签页
            with gr.Tab("🔍 图像分析"):
                gr.Markdown("### 上传图像进行分析")
                
                with gr.Row():
                    with gr.Column(scale=1):
                        analyze_image_input = gr.Image(
                            label="上传图像",
                            type="pil",
                            height=400
                        )
                        analyze_btn = gr.Button("🔍 分析图像", variant="primary")
                    
                    with gr.Column(scale=1):
                        analyze_output = gr.Textbox(
                            label="分析结果",
                            lines=15,
                            max_lines=20
                        )
                
                analyze_btn.click(
                    ImageGenerator.analyze_image,
                    inputs=[analyze_image_input],
                    outputs=[analyze_output]
                )
            
            # 批量生成标签页（新增功能）
            with gr.Tab("🚀 批量生成"):
                gr.Markdown("### 批量生成多组图像")
                
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 批量生成参数")
                        
                        batch_prompts = gr.Textbox(
                            label="批量提示词（每行一个）",
                            placeholder="美丽的日落映照在群山之上\n一只可爱的猫咪在玩毛线球\n充满未来感的城市天际线\n宁静的森林景象",
                            lines=8,
                            max_lines=12
                        )
                        
                        with gr.Row():
                            batch_model = gr.Dropdown(
                                choices=["Kolors"],
                                value="Kolors",
                                label="🎨 选择模型"
                            )
                            batch_size = gr.Dropdown(
                                choices=["512x512", "1024x1024", "1024x1792", "1792x1024"],
                                value="1024x1024",
                                label="📏 图像尺寸"
                            )
                        
                        with gr.Row():
                            batch_steps = gr.Slider(10, 50, 25, step=1, label="推理步数")
                            batch_guidance = gr.Slider(1.0, 20.0, 7.5, step=0.5, label="引导强度")
                        
                        batch_generate_btn = gr.Button("🚀 开始批量生成", variant="primary", size="lg")
                        
                        batch_info = gr.Textbox(
                            label="批量生成信息",
                            lines=10,
                            max_lines=15
                        )
                    
                    with gr.Column(scale=2):
                        gr.Markdown("### 🖼️ 批量生成结果预览")
                        gr.Markdown("*显示最新生成的4张图像*")
                        
                        with gr.Row():
                            batch_output1 = gr.Image(label="最新图像 1", height=250)
                            batch_output2 = gr.Image(label="最新图像 2", height=250)
                        with gr.Row():
                            batch_output3 = gr.Image(label="最新图像 3", height=250)
                            batch_output4 = gr.Image(label="最新图像 4", height=250)
                
                def batch_generate(prompts_text, model, size, steps, guidance):
                    """批量生成图像"""
                    try:
                        if not prompts_text.strip():
                            return None, None, None, None, "请输入批量提示词"
                        
                        # 解析提示词
                        prompts = [p.strip() for p in prompts_text.strip().split('\n') if p.strip()]
                        if not prompts:
                            return None, None, None, None, "请输入有效的提示词"
                        
                        print(f"🚀 开始批量生成，共 {len(prompts)} 个提示词")
                        
                        all_results = []
                        total_success = 0
                        total_images = 0
                        
                        info_msg = f"🚀 批量生成开始，共 {len(prompts)} 个提示词\n\n"
                        
                        # 为每个提示词生成4张图像
                        for idx, prompt in enumerate(prompts):
                            print(f"正在处理提示词 {idx+1}/{len(prompts)}: {prompt}")
                            
                            try:
                                # 调用原有的生成函数
                                img1, img2, img3, img4, result_info = ImageGenerator.generate_multiple_images(
                                    prompt, model, size, steps, guidance
                                )
                                
                                # 统计成功数量
                                batch_success = sum(1 for img in [img1, img2, img3, img4] if img is not None)
                                total_success += batch_success
                                total_images += 4
                                
                                info_msg += f"📝 提示词 {idx+1}: {prompt[:50]}{'...' if len(prompt) > 50 else ''}\n"
                                info_msg += f"   ✅ 成功: {batch_success}/4 张\n\n"
                                
                                # 保存最后一组结果用于预览
                                if idx == len(prompts) - 1:
                                    all_results = [img1, img2, img3, img4]
                                
                                time.sleep(1)  # 批量生成间隔
                                
                            except Exception as e:
                                info_msg += f"📝 提示词 {idx+1}: {prompt[:50]}{'...' if len(prompt) > 50 else ''}\n"
                                info_msg += f"   ❌ 失败: {str(e)}\n\n"
                                total_images += 4
                        
                        info_msg += f"🎯 批量生成完成！\n"
                        info_msg += f"📊 总计: {total_success}/{total_images} 张图像生成成功\n"
                        info_msg += f"📁 所有图像已保存到 outputs/images/ 目录\n"
                        
                        # 返回最后一组结果用于预览
                        if len(all_results) == 4:
                            return all_results[0], all_results[1], all_results[2], all_results[3], info_msg
                        else:
                            return None, None, None, None, info_msg
                        
                    except Exception as e:
                        error_msg = f"❌ 批量生成失败: {str(e)}"
                        print(error_msg)
                        return None, None, None, None, error_msg
                
                batch_generate_btn.click(
                    batch_generate,
                    inputs=[batch_prompts, batch_model, batch_size, batch_steps, batch_guidance],
                    outputs=[batch_output1, batch_output2, batch_output3, batch_output4, batch_info]
                )
        
        # 页脚信息
        gr.Markdown("""
        ---
        
        ### 📋 使用说明
        
        1. **图像生成（4张）**: 输入描述文本，一次性生成4张不同的图像
        2. **风格迁移（4张）**: 将一张图像的风格应用到另一张图像上，生成4个变体
        3. **垫图生成（4张）**: 基于参考图像生成相似风格的4张新图像
        4. **局部重绘（4张）**: 使用遮罩对图像的特定区域进行重绘，生成4个版本
        5. **图像分析**: 分析上传图像的基本信息和属性
        6. **批量生成**: 输入多个提示词，为每个提示词生成4张图像
        
        ### 💡 提示
        - 每个功能都会生成4张样例图像，让您有更多选择
        - 生成的图像会自动保存到 `outputs/` 目录下的对应子文件夹
        - 支持中英文提示词，建议使用英文以获得更好效果
        - 调整推理步数和引导强度可以影响图像质量和生成时间
        - 批量生成功能可以一次处理多个提示词，提高工作效率
        
        ### 🔧 技术特性
        - 每个功能统一生成4张样例图像
        - 使用标准 requests 库处理 multipart 数据
        - 支持多种图像格式和尺寸
        - 自动错误处理和重试机制
        - 详细的生成日志和状态反馈
        - 批量处理能力，适合大规模图像生成需求
        
        ### 📊 输出目录结构
        ```
        outputs/
        ├── images/          # 基础图像生成
        ├── style_transfer/  # 风格迁移结果
        ├── reference/       # 垫图生成结果
        └── inpainting/      # 局部重绘结果
        ```
        """)
    
    return app

def main():
    """主函数"""
    print("🚀 启动AI图像生成平台...")
    print(f"📁 输出目录: {os.path.abspath('outputs')}")
    print(f"📁 临时目录: {temp_dir}")
    print("🎨 每个功能都将生成4张样例图像")
    
    # 创建界面
    app = create_interface()
    
    # 启动应用
    app.launch(
        server_name="0.0.0.0",
        server_port=7860,
        share=False,
        show_error=True,
        quiet=False,
        inbrowser=True
    )

if __name__ == "__main__":
    main()
