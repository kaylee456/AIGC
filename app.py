#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
基于Gradio的AI图像生成界面
专注于图像生成功能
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

def create_multipart_data(fields, files):
    """手动创建multipart/form-data，不使用requests_toolbelt"""
    import uuid
    boundary = f"----formdata-{uuid.uuid4().hex}"
    
    data = []
    
    # 添加普通字段
    for key, value in fields.items():
        data.append(f'--{boundary}')
        data.append(f'Content-Disposition: form-data; name="{key}"')
        data.append('')
        data.append(str(value))
    
    # 添加文件字段
    for key, file_info in files.items():
        filename, file_data, content_type = file_info
        data.append(f'--{boundary}')
        data.append(f'Content-Disposition: form-data; name="{key}"; filename="{filename}"')
        data.append(f'Content-Type: {content_type}')
        data.append('')
        
        # 将二进制数据转换为字符串表示
        if isinstance(file_data, bytes):
            # 对于二进制数据，我们需要特殊处理
            data.append('BINARY_DATA_PLACEHOLDER')
        else:
            data.append(file_data)
    
    data.append(f'--{boundary}--')
    
    body = '\r\n'.join(data)
    
    # 替换二进制数据占位符
    body_bytes = body.encode('utf-8')
    for key, file_info in files.items():
        filename, file_data, content_type = file_info
        if isinstance(file_data, bytes):
            body_bytes = body_bytes.replace(b'BINARY_DATA_PLACEHOLDER', file_data, 1)
    
    return body_bytes, f'multipart/form-data; boundary={boundary}'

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
        """风格迁移功能"""
        try:
            if content_image is None or style_image is None:
                return None, "请上传内容图像和风格图像"
            
            print(f"🎨 开始风格迁移: {prompt}")
            
            # 保存上传的图像
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            content_path = f"temp/content_{timestamp}.jpg"
            style_path = f"temp/style_{timestamp}.jpg"
            
            content_image.save(content_path)
            style_image.save(style_path)
            
            # 准备multipart数据，不使用requests_toolbelt [[0]](#__0)
            fields = {
                "prompt": prompt,
                "model": model,
                "size": size,
                "steps": str(num_steps),
                "guidance_scale": str(guidance_scale),
                "strength": str(strength),
                "scale": str(scale)
            }
            
            files = {}
            
            # 读取图像文件
            with open(content_path, 'rb') as f:
                content_data = f.read()
            with open(style_path, 'rb') as f:
                style_data = f.read()
            
            files["image"] = (os.path.basename(content_path), content_data, "image/jpeg")
            files["style_image"] = (os.path.basename(style_path), style_data, "image/jpeg")
            
            # 使用标准requests发送multipart请求 [[1]](#__1)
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
            
            if response.status_code != 200:
                return None, f"API请求失败: {response.status_code} - {response.text}"
            
            output = response.json()
            
            # 处理返回的图像
            for i, image_data in enumerate(output["data"]):
                if "url" in image_data:
                    ext = image_data["url"].split('.')[-1].split('?')[0] or "jpg"
                    filename = f"outputs/style_transfer/style_transfer_{timestamp}_{i}.{ext}"
                    
                    img_response = requests.get(image_data["url"], timeout=30)
                    img_response.raise_for_status()
                    
                    with open(filename, "wb") as f:
                        f.write(img_response.content)
                    
                    return filename, f"✅ 风格迁移成功！\n📁 保存路径: {filename}"
                    
                elif "b64_json" in image_data:
                    image_bytes = base64.b64decode(image_data["b64_json"])
                    filename = f"outputs/style_transfer/style_transfer_{timestamp}_{i}.jpg"
                    
                    with open(filename, "wb") as f:
                        f.write(image_bytes)
                    
                    return filename, f"✅ 风格迁移成功！\n📁 保存路径: {filename}"
            
            return None, "❌ 未能获取到图像数据"
            
        except Exception as e:
            error_msg = f"❌ 风格迁移失败: {str(e)}"
            print(error_msg)
            return None, error_msg
    
    @staticmethod
    def reference_generation(reference_image, prompt, model="Kolors", size="1024x1024", 
                           num_steps=25, guidance_scale=6):
        """垫图功能（参考图像生成）"""
        try:
            if reference_image is None:
                return None, "请上传参考图像"
            
            print(f"🎨 开始垫图生成: {prompt}")
            
            # 将PIL图像转换为base64
            buffer = io.BytesIO()
            reference_image.save(buffer, format='JPEG')
            image_base64 = base64.b64encode(buffer.getvalue()).decode('utf-8')
            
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
                    filename = f"outputs/reference/reference_{timestamp}_{i}.{ext}"
                    
                    img_response = requests.get(image_data.url, timeout=30)
                    img_response.raise_for_status()
                    
                    with open(filename, "wb") as f:
                        f.write(img_response.content)
                    
                    return filename, f"✅ 垫图生成成功！\n📁 保存路径: {filename}"
                    
                elif image_data.b64_json:
                    image_bytes = base64.b64decode(image_data.b64_json)
                    filename = f"outputs/reference/reference_{timestamp}_{i}.jpg"
                    
                    with open(filename, "wb") as f:
                        f.write(image_bytes)
                    
                    return filename, f"✅ 垫图生成成功！\n📁 保存路径: {filename}"
            
            return None, "❌ 未能获取到图像数据"
            
        except Exception as e:
            error_msg = f"❌ 垫图生成失败: {str(e)}"
            print(error_msg)
            return None, error_msg
    
    @staticmethod
    def inpainting(image, mask, prompt, model="Kolors", size="1024x1024", 
                  num_steps=25, guidance_scale=6):
        """局部重绘功能"""
        try:
            if image is None or mask is None:
                return None, "请上传原图和遮罩图"
            
            print(f"🎨 开始局部重绘: {prompt}")
            
            # 保存上传的图像
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            image_path = f"temp/inpaint_image_{timestamp}.png"
            mask_path = f"temp/inpaint_mask_{timestamp}.png"
            
            image.save(image_path)
            mask.save(mask_path)
            
            # 使用标准requests发送multipart请求 [[2]](#__2)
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
            
            if response.status_code != 200:
                return None, f"API请求失败: {response.status_code} - {response.text}"
            
            output = response.json()
            
            # 处理返回的图像
            for i, image_data in enumerate(output["data"]):
                if "url" in image_data:
                    ext = image_data["url"].split('.')[-1].split('?')[0] or "jpg"
                    filename = f"outputs/inpainting/inpaint_{timestamp}_{i}.{ext}"
                    
                    img_response = requests.get(image_data["url"], timeout=30)
                    img_response.raise_for_status()
                    
                    with open(filename, "wb") as f:
                        f.write(img_response.content)
                    
                    return filename, f"✅ 局部重绘成功！\n📁 保存路径: {filename}"
                    
                elif "b64_json" in image_data:
                    image_bytes = base64.b64decode(image_data["b64_json"])
                    filename = f"outputs/inpainting/inpaint_{timestamp}_{i}.jpg"
                    
                    with open(filename, "wb") as f:
                        f.write(image_bytes)
                    
                    return filename, f"✅ 局部重绘成功！\n📁 保存路径: {filename}"
            
            return None, "❌ 未能获取到图像数据"
            
        except Exception as e:
            error_msg = f"❌ 局部重绘失败: {str(e)}"
            print(error_msg)
            return None, error_msg
    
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
            max-width: 1600px !important;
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
                            placeholder="例如: a white siamese cat sitting on a wooden table, realistic style, high quality, detailed fur",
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
            with gr.Tab("🎭 风格迁移"):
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
                        
                        style_btn = gr.Button("🎭 开始风格迁移", variant="primary")
                    
                    with gr.Column(scale=1):
                        gr.Markdown("### 🖼️ 风格迁移结果")
                        style_output = gr.Image(label="结果图像", height=400)
                        style_info = gr.Textbox(label="处理信息", lines=5)
                
                style_btn.click(
                    ImageGenerator.style_transfer,
                    inputs=[content_image, style_image, style_prompt, model_select, size_select, 
                           style_steps, style_guidance, style_strength, style_scale],
                    outputs=[style_output, style_info]
                )
            
            # 垫图标签页
            with gr.Tab("🖼️ 垫图生成"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 垫图参数")
                        
                        ref_prompt = gr.Textbox(
                            label="生成描述",
                            placeholder="generate a same style image",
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
                        
                        ref_btn = gr.Button("🖼️ 开始垫图生成", variant="primary")
                    
                    with gr.Column(scale=1):
                        gr.Markdown("### 🖼️ 垫图结果")
                        ref_output = gr.Image(label="生成图像", height=400)
                        ref_info = gr.Textbox(label="处理信息", lines=5)
                
                ref_btn.click(
                    ImageGenerator.reference_generation,
                    inputs=[ref_image, ref_prompt, model_select, size_select, ref_steps, ref_guidance],
                    outputs=[ref_output, ref_info]
                )
            
            # 局部重绘标签页
            with gr.Tab("✏️ 局部重绘"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### 📝 重绘参数")
                        
                        inpaint_prompt = gr.Textbox(
                            label="重绘描述",
                            placeholder="A sunlit indoor lounge area with a pool containing a flamingo",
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
                        
                        inpaint_btn = gr.Button("✏️ 开始局部重绘", variant="primary")
                    
                    with gr.Column(scale=1):
                        gr.Markdown("### 🖼️ 重绘结果")
                        inpaint_output = gr.Image(label="重绘图像", height=400)
                        inpaint_info = gr.Textbox(label="处理信息", lines=5)
                
                inpaint_btn.click(
                    ImageGenerator.inpainting,
                    inputs=[inpaint_image, inpaint_mask, inpaint_prompt, model_select, size_select, 
                           inpaint_steps, inpaint_guidance],
                    outputs=[inpaint_output, inpaint_info]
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
        
        # 页脚信息
        gr.Markdown("""
        ---
        
        ### 📋 使用说明
        
        1. **图像生成（4张）**: 输入描述文本，一次性生成4张不同的图像
        2. **风格迁移**: 将一张图像的风格应用到另一张图像上
        3. **垫图生成**: 基于参考图像生成相似风格的新图像
        4. **局部重绘**: 使用遮罩对图像的特定区域进行重绘
        5. **图像分析**: 分析上传图像的基本信息和属性
        
        ### 💡 提示
        - 生成的图像会自动保存到 `outputs/` 目录下的对应子文件夹
        - 支持中英文提示词，建议使用英文以获得更好效果
        - 调整推理步数和引导强度可以影响图像质量和生成时间
        
        ### 🔧 技术特性
        - 不使用 requests_toolbelt，使用标准 requests 库处理 multipart 数据 
        - 支持多种图像格式和尺寸
        - 自动错误处理和重试机制
        - 详细的生成日志和状态反馈
        """)
    
    return app

def main():
    """主函数"""
    print("🚀 启动AI图像生成平台...")
    print(f"📁 输出目录: {os.path.abspath('outputs')}")
    print(f"📁 临时目录: {temp_dir}")
    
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
