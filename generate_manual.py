#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
软著使用手册自动生成工具
根据配置文件和图片自动生成使用手册Markdown文档
"""

import os
import json
import base64
import requests
from pathlib import Path
from typing import List, Dict, Optional


class ManualGenerator:
    def __init__(self, config_path: str = "config.json"):
        """初始化生成器"""
        self.config = self.load_config(config_path)
        self.photo_folder = self.config.get("photo_folder", "photo")
        self.output_file = self.config.get("output_file", "使用手册.md")
        self.api_url = self.config.get("api_url")
        self.api_key = self.config.get("api_key")
        self.model = self.config.get("model")

    def load_config(self, config_path: str) -> dict:
        """加载配置文件"""
        try:
            with open(config_path, 'r', encoding='utf-8') as f:
                config = json.load(f)
            return config
        except FileNotFoundError:
            print(f"错误: 配置文件 {config_path} 不存在")
            raise
        except json.JSONDecodeError:
            print(f"错误: 配置文件 {config_path} 格式错误")
            raise

    def get_image_files(self) -> List[str]:
        """获取photo文件夹中的所有图片文件，按文件名排序"""
        if not os.path.exists(self.photo_folder):
            print(f"错误: 图片文件夹 {self.photo_folder} 不存在")
            return []

        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.webp']
        image_files = []

        for file in os.listdir(self.photo_folder):
            file_path = os.path.join(self.photo_folder, file)
            if os.path.isfile(file_path):
                ext = os.path.splitext(file)[1].lower()
                if ext in image_extensions:
                    image_files.append(file_path)

        # 按文件名排序
        image_files.sort()
        return image_files

    def encode_image_to_base64(self, image_path: str) -> Optional[str]:
        """将图片编码为base64格式"""
        try:
            with open(image_path, 'rb') as f:
                image_data = f.read()
                base64_image = base64.b64encode(image_data).decode('utf-8')
            return base64_image
        except Exception as e:
            print(f"错误: 无法读取图片 {image_path}: {e}")
            return None

    def get_image_extension(self, image_path: str) -> str:
        """获取图片文件扩展名"""
        ext = os.path.splitext(image_path)[1].lower()
        # 映射到MIME类型
        mime_map = {
            '.jpg': 'jpeg',
            '.jpeg': 'jpeg',
            '.png': 'png',
            '.gif': 'gif',
            '.bmp': 'bmp',
            '.webp': 'webp'
        }
        return mime_map.get(ext, 'jpeg')

    def call_text_api(self, prompt: str) -> Optional[str]:
        """调用文本API生成内容"""
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": prompt
                }
            ],
            "temperature": self.config.get("temperature", 0.7),
            "max_tokens": self.config.get("max_tokens", 1000)
        }

        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()

            result = response.json()
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")

            if content:
                return content.strip()
            else:
                return None

        except requests.exceptions.RequestException as e:
            print(f"错误: API请求失败 - {e}")
            return None
        except Exception as e:
            print(f"错误: 处理响应时出错 - {e}")
            return None

    def analyze_image_with_vl(self, image_path: str) -> Optional[Dict[str, str]]:
        """使用VL模型分析图片，生成使用说明和标题"""
        print(f"正在分析图片: {image_path}")

        # 编码图片
        base64_image = self.encode_image_to_base64(image_path)
        if not base64_image:
            return None

        image_type = self.get_image_extension(image_path)

        # 构建请求
        headers = {
            "Content-Type": "application/json",
            "Authorization": f"Bearer {self.api_key}"
        }

        # 构建消息
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "image_url",
                            "image_url": {
                                "url": f"data:image/{image_type};base64,{base64_image}"
                            }
                        },
                        {
                            "type": "text",
                            "text": """请分析这个软件界面，提供两部分内容：

1. 详细描述（2-3句话）：描述界面的功能和操作步骤，重点说明用户可以做什么操作。如果图片中有红色框、红色标注或红色高亮区域，务必重点说明这些被标注的功能或操作。
2. 简短标题（8-15字）：用简洁的词语概括这个界面的核心功能。

请按以下JSON格式返回（只返回JSON，不要其他内容）：
{"description": "详细描述内容", "title": "简短标题"}"""
                        }
                    ]
                }
            ],
            "temperature": self.config.get("temperature", 0.7),
            "max_tokens": self.config.get("max_tokens", 1000)
        }

        try:
            response = requests.post(
                self.api_url,
                headers=headers,
                json=payload,
                timeout=60
            )
            response.raise_for_status()

            result = response.json()
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "")

            if content:
                # 尝试解析JSON
                try:
                    # 提取JSON部分（可能包含markdown代码块）
                    import re
                    json_match = re.search(r'\{.*?\}', content, re.DOTALL)
                    if json_match:
                        parsed = json.loads(json_match.group())
                        print(f"✓ 分析完成")
                        return {
                            "description": parsed.get("description", content).strip(),
                            "title": parsed.get("title", "界面说明").strip()
                        }
                except:
                    pass

                # 如果解析失败，返回默认格式
                print(f"✓ 分析完成（使用默认格式）")
                return {
                    "description": content.strip(),
                    "title": "界面说明"
                }
            else:
                print(f"警告: 模型返回空内容")
                return None

        except requests.exceptions.RequestException as e:
            print(f"错误: API请求失败 - {e}")
            return None
        except Exception as e:
            print(f"错误: 处理响应时出错 - {e}")
            return None

    def generate_section_4(self, image_files: List[str]) -> tuple:
        """生成第4部分：使用说明，并返回所有描述用于后续生成引言和系统介绍"""
        content = "# 4. 使用说明\n\n"
        descriptions = []

        for idx, image_file in enumerate(image_files, 1):
            print(f"\n处理第 {idx}/{len(image_files)} 张图片...")

            # 使用VL模型分析图片
            result = self.analyze_image_with_vl(image_file)

            if result:
                desc = result.get("description", "")
                title = result.get("title", "界面说明")

                # 添加序号和描述
                content += f"{idx}、{desc}\n\n"
                descriptions.append(desc)

                # 添加图片引用（相对路径）
                image_name = os.path.basename(image_file)
                content += f"![图{idx}]({self.photo_folder}/{image_name})\n\n"
                content += f"图{idx} {title}\n\n"
                content += " \n\n"
            else:
                # 如果API调用失败，使用占位符
                content += f"{idx}、（此处为界面功能描述）\n\n"
                descriptions.append("（界面功能描述）")

                # 添加图片引用（相对路径）
                image_name = os.path.basename(image_file)
                content += f"![图{idx}]({self.photo_folder}/{image_name})\n\n"
                content += f"图{idx} 界面说明\n\n"
                content += " \n\n"

        return content, descriptions

    def generate_purpose_and_intro(self, software_name: str, descriptions: List[str]) -> tuple:
        """根据软件名称和功能描述，使用AI生成编写目的和系统介绍"""
        print("\n" + "=" * 50)
        print("正在生成编写目的和系统介绍...")
        print("=" * 50)

        # 合并所有功能描述
        features_text = "\n".join([f"{i+1}. {desc}" for i, desc in enumerate(descriptions)])

        # 生成编写目的
        purpose_prompt = f"""根据以下信息生成软著使用手册的"编写目的"部分：

软件名称：{software_name}

要求：
1. 字数要求：50-100字
2. 2-3句话说明编写本手册的目的和意义
3. 强调方便用户使用、减少误操作、提高使用效率等
4. 可以适当说明该软件的应用场景或目标用户
5. 语言简洁专业
6. 直接输出内容，不要额外的说明或标题

示例格式：为方便用户使用我们设计开发的XXX系统，减少误操作，提高工作效率，特编写本用户手册。本手册详细介绍了系统的各项功能及操作方法，帮助用户快速掌握系统的使用技巧，充分发挥系统的各项功能。"""

        purpose = self.call_text_api(purpose_prompt)
        if not purpose:
            purpose = f"为方便用户使用我们设计开发的{software_name}，减少误操作，特编写本用户手册。"
        print("✓ 编写目的生成完成")

        # 生成系统介绍
        intro_prompt = f"""根据以下信息生成软著使用手册的"系统介绍"部分：

软件名称：{software_name}

软件功能列表：
{features_text}

要求：
1. 2-3句话概括系统的主要功能
2. 提炼关键功能点，不要逐条列举
3. 语言简洁专业
4. 直接输出内容，不要额外的说明

示例格式：本软著搭建了一个基于"XXX"的系统，其中包括功能A、功能B和功能C等。"""

        system_intro = self.call_text_api(intro_prompt)
        if not system_intro:
            system_intro = f'本软著搭建了一个基于"{software_name}"的系统，提供了相关功能。'
        print("✓ 系统介绍生成完成")

        return purpose, system_intro

    def generate_manual(self):
        """生成完整的使用手册"""
        print("=" * 50)
        print("开始生成软著使用手册")
        print("=" * 50)

        # 读取模板
        template_file = "XXXX使用手册模板.md"
        if not os.path.exists(template_file):
            print(f"错误: 模板文件 {template_file} 不存在")
            return

        with open(template_file, 'r', encoding='utf-8') as f:
            template_content = f.read()

        software_name = self.config.get("software_name", "XXX系统")

        # 获取图片文件
        image_files = self.get_image_files()
        if not image_files:
            print("警告: 未找到任何图片文件")
            section_4 = "# 4. 使用说明\n\n（未找到图片文件）\n\n"
            descriptions = []
        else:
            print(f"\n找到 {len(image_files)} 张图片")
            section_4, descriptions = self.generate_section_4(image_files)

        # 使用AI生成编写目的和系统介绍
        if descriptions:
            purpose, system_intro = self.generate_purpose_and_intro(software_name, descriptions)
        else:
            purpose = f"为方便用户使用我们设计开发的{software_name}，减少误操作，特编写本用户手册。"
            system_intro = f'本软著搭建了一个基于"{software_name}"的系统，提供了相关功能。'

        # 生成第1部分
        section_1 = f"# 1. 引言\n\n## 1.1. 编写目的\n\n{purpose}\n\n"

        # 生成第2部分
        section_2 = f"# 2. 系统介绍\n\n{system_intro}\n\n"

        # 读取模板中的第3部分（运行环境）
        section_3_start = template_content.find("# 3. 运行环境")
        section_3_end = template_content.find("# 4. 使用说明")
        if section_3_start != -1 and section_3_end != -1:
            section_3 = template_content[section_3_start:section_3_end]
        else:
            section_3 = "# 3. 运行环境\n\n（请手动填写）\n\n"

        # 组合完整文档
        output_name = f"{software_name}使用手册"
        full_content = f"# {output_name}\n\n{section_1}{section_2}{section_3}{section_4}"

        # 写入输出文件
        output_path = self.output_file
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(full_content)

        print("\n" + "=" * 50)
        print(f"✓ 使用手册已生成: {output_path}")
        print("=" * 50)


def main():
    """主函数"""
    try:
        generator = ManualGenerator()
        generator.generate_manual()
    except Exception as e:
        print(f"\n程序执行出错: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()