#!/usr/bin/env python3
"""
电商商品图合成 - 异步任务查询接口（真实调用时使用）
调用方式: python scripts/query_task.py --task-id "任务ID"

说明:
    1. 仅使用 Python 标准库，无需安装第三方依赖。
    2. appKey 获取方式：通过手机验证获取，详见 skill.md 前置准备；
       脚本优先从环境变量 SHOWAPI_APP_KEY 读取，未设置时运行时交互式输入。
    3. 本脚本仅负责按 task_id 查询任务状态与结果，不提交新任务；
       请循环调用直至任务完成，每轮查询后应将返回的核心内容即时同步给用户。
"""

import argparse
import json
import os
import getpass
import urllib.request
import urllib.error
import urllib.parse

# 请求超时时间（秒）
REQUEST_TIMEOUT = 30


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


def query_task(task_id: str) -> dict:
    """
    查询异步生图任务结果

    Args:
        task_id: 异步任务ID（由 execute_task.py 提交任务后返回）

    Returns:
        dict: 任务查询结果。任务完成后 showapi_res_body 包含
              task_id、final_prompt、final_image_url 等字段。
    """
    # 1. 入参校验与数据清洗
    if not task_id or not str(task_id).strip():
        raise ValueError("task_id 不能为空，请传入 execute_task.py 返回的任务ID。")
    task_id = str(task_id).strip()

    # 2. 获取凭证：优先环境变量，无则运行时交互式询问
    app_key = _get_app_key()

    # 3. 构建请求
    url = f"https://route.showapi.com/flow/task/query/{task_id}"
    headers = {"Content-Type": "application/json"}

    # 4. 构建查询参数（包含 appKey）
    query_params = urllib.parse.urlencode({"appKey": app_key})
    full_url = f"{url}?{query_params}"

    # 5. 发起请求
    req = urllib.request.Request(full_url, headers=headers, method="GET")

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
    parser = argparse.ArgumentParser(description="电商商品图合成 - 异步任务查询")
    parser.add_argument("--task-id", "-t", required=True, help="异步任务ID")

    args = parser.parse_args()

    result = query_task(args.task_id)

    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()