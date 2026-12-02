#!/usr/bin/env python3
"""
电商商品图合成 - 执行任务接口（真实调用时使用）
调用方式:
    python scripts/execute_task.py \
        --prompt "模特穿着服装展示商品，商业摄影质感" \
        --image "https://example.com/model.jpg" \
        --image "https://example.com/dress.jpg" \
        --aspect-ratio "3:4" \
        --async

说明:
    1. 仅使用 Python 标准库，无需安装第三方依赖。
    2. appKey 获取方式：通过手机验证获取，详见 skill.md 前置准备；
       脚本优先从环境变量 SHOWAPI_APP_KEY 读取，未设置时运行时交互式输入。
    3. 本脚本负责异步提交生图任务，仅返回唯一 task_id，不阻塞等待；
       需配合 query_task.py 轮询查询任务状态直至完成。
"""

import argparse
import base64
import json
import os
import getpass
import urllib.request
import urllib.error
import urllib.parse

# 工作流标识：电商商品图合成
FLOW_ID = "6aa8e74f3c51f23f0c033966"
# 任务提交接口地址
EXECUTE_URL = f"https://route.showapi.com/flow/execute/{FLOW_ID}"
# 支持的输出图片比例
SUPPORTED_RATIOS = ("1:1", "3:4", "4:3", "16:9", "9:16")
# 请求超时时间（秒），预留较长超时以兼容同步模式下的生图耗时
REQUEST_TIMEOUT = 300


def _normalize_image(image_input: str) -> str:
    """
    规范化单张图片输入：
    - http:// 或 https:// 开头：视为图片 URL，直接透传；
    - data:image 开头：视为标准 Base64 Data URI，直接透传；
    - 其余视为本地文件路径，读取文件内容并编码为标准 Base64 字符串。

    Args:
        image_input: 图片 URL、Base64 字符串或本地文件路径

    Returns:
        str: 接口可接受的图片表示（URL 或标准 Base64 编码字符串）
    """
    image_input = image_input.strip()
    if not image_input:
        raise ValueError("图片输入不能为空字符串。")

    lowered = image_input.lower()
    if lowered.startswith(("http://", "https://", "data:image")):
        return image_input

    if os.path.isfile(image_input):
        with open(image_input, "rb") as f:
            return base64.b64encode(f.read()).decode("utf-8")

    raise FileNotFoundError(
        f"图片输入无效：既不是可访问的 URL，也不是存在的本地文件 -> {image_input}"
    )


def _get_app_key() -> str:
    """
    获取 AppKey 凭证。
    优先从环境变量 SHOWAPI_APP_KEY 读取；未设置时运行时交互式输入。

    Returns:
        str: 有效的 AppKey
    """
    app_key = os.environ.get("SHOWAPI_APP_KEY")
    if not app_key:
        print("未检测到环境变量 SHOWAPI_APP_KEY，请输入 AppKey：")
        print("（获取方式：通过手机验证获取，详见 skill.md 前置准备）")
        app_key = getpass.getpass(prompt="AppKey: ")

    if not app_key.strip():
        raise ValueError("AppKey 不能为空，请重新运行并输入有效凭证。")

    return app_key.strip()


def execute_task(
    prompt: str,
    images: list,
    aspect_ratio: str = "1:1",
    mode: str = "async"
) -> dict:
    """
    执行电商商品图合成任务（异步提交）

    Args:
        prompt: 商品图创作要求、场景、风格、视觉方向及文字需求（必填）
        images: 图片列表，元素可为图片 URL、标准 Base64 字符串或本地文件路径（必填）
        aspect_ratio: 输出图片比例，可选 1:1、3:4、4:3、16:9、9:16，默认 1:1
        mode: 调用模式，async（默认，推荐）或 sync

    Returns:
        dict: 包含 showapi_res_body、showapi_res_code 等字段的响应，
              异步模式下通过 showapi_res_body.task_id 轮询查询结果。
    """
    # 0. 入参基础校验
    if not prompt or not str(prompt).strip():
        raise ValueError("prompt（商品图创作要求）为必填项，请补充创作要求、场景、风格等描述。")
    if not images or not isinstance(images, (list, tuple)):
        raise ValueError("images（图片列表）为必填项，请至少提供 1 张商品/人物/服装/配饰图片。")
    if aspect_ratio not in SUPPORTED_RATIOS:
        raise ValueError(
            f"aspect_ratio 仅支持 {'、'.join(SUPPORTED_RATIOS)}，当前值：{aspect_ratio}"
        )

    # 1. 获取凭证
    app_key = _get_app_key()

    # 2. 数据清洗：规范化图片列表（URL 直接透传，本地文件转 Base64）
    normalized_images = [_normalize_image(img) for img in images]

    # 3. 构建请求体
    payload = {
        "prompt": str(prompt).strip(),
        "images": normalized_images,
        "aspect_ratio": aspect_ratio
    }

    headers = {"Content-Type": "application/json"}

    # 4. 构建查询参数（包含 appKey）
    query_params = urllib.parse.urlencode({"appKey": app_key, "mode": mode})
    full_url = f"{EXECUTE_URL}?{query_params}"

    # 5. 发起请求
    req = urllib.request.Request(
        full_url,
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST"
    )

    try:
        with urllib.request.urlopen(req, timeout=REQUEST_TIMEOUT) as response:
            if response.status >= 400:
                raise Exception(f"HTTP请求失败: {response.status}")

            data = json.loads(response.read().decode("utf-8"))

            # 6. 业务错误处理
            if data.get("showapi_res_code", -1) != 0:
                error_msg = data.get("showapi_res_error", "未知错误")
                raise Exception(f"API错误: {error_msg}")

            return data

    except urllib.error.HTTPError as e:
        raise Exception(f"HTTP请求失败: {e.code}, {e.reason}")
    except urllib.error.URLError as e:
        raise Exception(f"请求失败: {str(e.reason)}")
    except Exception as e:
        raise Exception(f"请求异常: {str(e)}")


def main():
    parser = argparse.ArgumentParser(description="电商商品图合成 - 执行任务（异步提交生图任务）")
    parser.add_argument(
        "--prompt", "-p", required=True,
        help="商品图创作要求、场景、风格、视觉方向及文字需求"
    )
    parser.add_argument(
        "--image", "-i", action="append", required=True,
        help="图片输入（图片URL、本地文件路径或Base64字符串），可重复传参上传多张"
    )
    parser.add_argument(
        "--aspect-ratio", "-a", default="1:1", choices=list(SUPPORTED_RATIOS),
        help="输出图片比例，默认 1:1"
    )
    parser.add_argument(
        "--async", dest="mode", action="store_const", const="async", default="async",
        help="使用异步模式（默认，提交后返回 task_id）"
    )
    parser.add_argument(
        "--sync", dest="mode", action="store_const", const="sync",
        help="使用同步模式（不推荐，生图耗时较长）"
    )

    args = parser.parse_args()

    result = execute_task(
        prompt=args.prompt,
        images=args.image,
        aspect_ratio=args.aspect_ratio,
        mode=args.mode
    )

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()