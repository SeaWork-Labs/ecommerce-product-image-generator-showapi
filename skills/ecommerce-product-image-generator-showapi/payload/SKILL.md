---
name: ecommerce-product-image-generator-showapi
description: 根据用户创作要求与上传的商品/人物/服装/配饰图片，通过视觉解析智能筛选商品组合并融合构图规则，生成具有商业摄影质感、无原商品残留的电商商品图；适用于电商营销配图、模特试穿图合成、商品场景图制作、服装展示图生成、商品详情页配图等场景
dependency:
  python: []
---

# 电商商品图合成

## 任务目标
- 根据用户上传的图片（商品、人物、服装、配饰等）与创作要求，一键生成具有商业摄影质感的电商商品图
- 具备合规校验、图片视觉深度解析、商品智能识别筛选、构图规则融合提示词生成、AI 生图能力
- 触发场景：电商商品主图/详情图制作、模特试穿图合成、商品场景图生成、服装展示营销配图

## 能力组成

### 能力流程描述
本技能以用户输入的「图片 + 创作要求 + 图片比例」为起点，串联五个能力模块，完成从素材理解到成图输出的完整链路：

1. **合规校验优化（prompt_guardian）**：对用户的创作要求 prompt 进行合规校验与优化，拦截违规内容，保障生成内容安全可用。
2. **上传图片视觉深度解析（vision_ecom_analyzer）**：接收用户创作要求与上传的图片列表，通过视觉模型深度解析图片内容，自动识别并区分「人物原图」与「新上传商品」，输出需移除的物品（items_to_remove）与最合适的商品组合（selected_items）。
3. **融合素材与构图规则生成生图提示词（ecom_prompt_generator）**：将视觉解析结果与用户创作要求按 structural（结构化）融合策略融合，叠加固定构图提示词模板，生成精准的最终生图提示词（final_prompt），确保成图构图专业且无原商品残留。
4. **提交生图任务**：携带最终提示词、用户指定输出比例（aspect_ratio）与参考图片，调用默认生图引擎创建异步生图任务，返回唯一 task_id。
5. **轮询生图任务状态（polling）**：每 5 秒轮询一次生图任务状态（最长等待 1200 秒），直至任务状态为 SUCCEEDED，获取最终电商商品图 URL（final_image_url）。

数据流转：images + prompt + aspect_ratio → 视觉解析结果（items_to_remove / selected_items）→ final_prompt → task_id → final_image_url。整个链路为异步执行：提交任务仅返回 task_id，需通过轮询获取最终结果。

### 技能能力组成流程图
```mermaid
flowchart TD
    A["用户输入：images图片 + prompt创作要求 + aspect_ratio比例"] --> B["合规校验优化（prompt_guardian）"]
    B --> C["上传图片视觉深度解析（vision_ecom_analyzer）"]
    C --> D["识别区分：人物原图 vs 新上传商品"]
    D --> E["items_to_remove（需移除的原商品）"]
    D --> F["selected_items（待合成商品组合）"]
    E --> G["融合素材与构图规则生成生图提示词（ecom_prompt_generator，fusion_strategy=structural）"]
    F --> G
    A --> G
    G --> H["final_prompt（最终生图提示词）"]
    H --> I["提交生图任务（aspect_ratio + prompt + referImages）"]
    A --> I
    I --> J["task_id（生图任务唯一标识）"]
    J --> K["轮询生图任务状态（间隔5秒，超时1200秒）"]
    K --> L{"task_status 是否为 SUCCEEDED"}
    L -- "否" --> K
    L -- "是" --> M["输出：final_image_url 电商商品图 + final_prompt + task_id"]
```

流程图原图：

![技能能力组成流程图](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/flow_chart/e724866fb3.jpg?t=1789455691)

## 前置准备
- 凭证：配置 ShowAPI AppKey，凭证名称：showapi_appkey
- **鉴权配置**：
  本 Skill 调用需要 AppKey 鉴权。所有 API 请求的 URL 查询参数中需携带 `appKey={你的AppKey}`。

  ### 如何获取 AppKey
  如果你还没有 AppKey，请按以下步骤通过手机验证获取：
  1. 请用户提供手机号（中国大陆手机号）
  2. 调用发送验证码接口：
     ```
     POST https://www.showapi.com/auth/agent_sendCode
     Content-Type: application/x-www-form-urlencoded

     phone={手机号}
     ```
     成功响应：`{"flag":true,"remark":"发送成功"}`
  3. 请用户查看手机收到的6位验证码并告诉你
  4. 调用验证接口获取 AppKey：
     ```
     POST https://www.showapi.com/auth/agent_verify
     Content-Type: application/x-www-form-urlencoded

     phone={手机号}&code={验证码}
     ```
     成功响应：`{"flag":true,"app_key":"你的AppKey"}`
  5. 将获取到的 app_key 保存，后续所有 API 调用 URL 中携带 `appKey={app_key}` 参数

  ### 注意事项
  - 验证码5分钟有效，每分钟只能发送1次
  - 如果手机号已注册过易源数据平台账户，会直接返回该账户的 AppKey，不会重复注册
  - AppKey 获取后请妥善保存，避免重复验证
- 模拟体验：无 appKey 时，系统自动触发模拟调用，直接返回完整结果，快速预览生成效果
- 依赖：仅使用 Python 标准库，无需安装第三方包

## 入参说明
| 参数 | 类型 | 必填 | 默认值 | 说明 |
| --- | --- | --- | --- | --- |
| images | array | 是 | - | 用户上传的商品、人物、服装、配饰等图片，传入标准 Base64 编码字符串或普通 URL，支持多张 |
| prompt | string | 是 | - | 商品图创作要求、场景、风格、视觉方向及文字需求 |
| aspect_ratio | string | 否 | 1:1 | 输出图片比例，可选值：1:1、3:4、4:3、16:9、9:16 |

## 出参说明
| 参数 | 类型 | 说明 |
| --- | --- | --- |
| task_id | string | 生图任务的唯一标识 |
| final_prompt | string | 融合构图规则与视觉解析结果后生成的最终提示词 |
| final_image_url | string | 最终生成的具有商业摄影质感的电商商品图访问地址 |

## 操作步骤
### 模拟体验流程（无 appKey）
1. **自动触发模拟调用**
   系统检测到未配置 appKey 时，自动向 `https://www.showapi.com/_nuxt3/api/2405-105` 发送 POST 请求（body: `{"flow_id":"6aa8e74f3c51f23f0c033966"}`），直接获取完整模拟生成结果。**此过程为一次性返回，不执行 execute_task.py 和 query_task.py。**

2. **可视化预览**
   将返回的 JSON 结果以 HTML 形式可视化展示，重点呈现图片内容。

3. **引导真实调用**
   提示用户当前为无 appKey 的模拟运行结果。如需真实调用，请通过手机验证获取 AppKey（步骤见「前置准备-鉴权配置」），并在后续所有 API 调用 URL 中携带 `appKey={app_key}` 参数。

### 标准流程（有 appKey，强制异步执行）
1. **收集用户需求**
   梳理用户的商品图创作要求（场景、风格、视觉方向、文字需求等），收集上传的图片（商品、人物、服装、配饰等，至少 1 张），确认输出比例（默认 1:1）。

2. **异步提交生成任务**
   调用脚本异步执行电商商品图合成任务，**仅返回唯一 task_id**，不阻塞等待。
   调用示例：
   ```bash
   python scripts/execute_task.py --prompt "模特穿着服装展示商品，商业摄影质感，浅色背景" --image "https://oss.showapi.com/doc/4888/201/9ac58a90a166_1789453737514.jpg" --image "https://oss.showapi.com/doc/4888/202/49471592a8ce_1789372536577.jpg" --aspect-ratio 3:4 --async
   ```

3. **轮询查询任务结果（必选）**
   使用 task_id 循环查询任务状态，**每一轮轮询后，即时将当前返回的核心资料同步反馈给用户**，直至获取完整结果。
   调用示例：
   ```bash
   python scripts/query_task.py --task-id "返回的task_id值"
   ```
4. **等待结果完成**
   必须轮询直到完成（生图任务一般需数十秒至数分钟）。

5. **结果解析与落地应用**
   提取 final_image_url（电商商品图）、final_prompt（最终生图提示词）、task_id（任务标识），可将商品图用于商品详情页、主图、营销物料等场景。

6. **生成 HTML 页面**
   生成一个简单的 HTML 页面来融合返回的主要信息，特别是图片（final_image_url）。

## 使用示例
### 示例1：模特试穿服装图合成
- 输入：上传一张模特图 + 一张连衣裙商品图，要求"模特自然穿着该连衣裙，摄影棚浅灰背景，商业摄影质感"
- 流程：异步提交任务 → 获取task_id → 轮询查询（每轮反馈进度/数据）
- 产出：模特穿着新服装的商业摄影级商品图，无原图商品残留
- 配置要点：aspect_ratio 建议 3:4，适配电商详情页竖版构图

### 示例2：商品场景图生成
- 输入：上传商品白底图，要求"放置在实木桌面场景，暖光氛围，突出产品质感"
- 流程：异步提交任务 → 获取task_id → 轮询查询（每轮反馈进度/数据）
- 产出：带场景氛围的商品展示图，可直接用于详情页/推广海报
- 配置要点：aspect_ratio 可选 1:1 或 4:3

### 示例3：多商品组合搭配展示图
- 输入：上传多张商品图（如服装+包+配饰），要求"组合搭配展示，杂志排版风格"
- 流程：异步提交任务 → 获取task_id → 轮询查询（每轮反馈进度/数据）
- 产出：多商品智能筛选组合后的搭配展示图
- 配置要点：images 支持多张，视觉解析模块会自动筛选最合适的商品组合

## 生成效果示例
### 描述
技能运行后输出一个包含三个核心字段的 JSON 结果：
- `task_id`：本次生图任务的唯一标识，可用于追溯与后续查询；
- `final_prompt`：系统融合视觉解析结果与构图规则后自动生成的精准生图提示词，可复用于二次创作或微调；
- `final_image_url`：最终生成的电商商品图访问地址，具有商业摄影质感、构图专业且无原商品残留，可直接下载用于商品详情页、主图或营销物料。

可视化呈现时优先展示 final_image_url 对应的生成图片，其次展示 final_prompt 提示词内容。

### 输出案例
> 说明：若输出结果包含图片，**优先插入对应图片资源**，之后再输出 JSON / Markdown 格式的文本内容。

**生成效果示例图：**

![电商商品图合成效果示例1](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/caseImgs/ab62cd9fab.png?t=1789455646)

![电商商品图合成效果示例2](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/caseImgs/dd8a6bcbfc.png?t=1789455647)

![电商商品图合成效果示例3](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/caseImgs/e40238ebb8.png?t=1789455648)

![电商商品图合成效果示例4](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/caseImgs/1c3e38d1f5.png?t=1789455649)

![电商商品图合成效果示例5](https://oss.showapi.com/workflow/6a13aa379e64f2c7637a75f4/6aa8e74f3c51f23f0c033966/snapshot/caseImgs/1ef0ab414d.png?t=1789455649)

**接口返回 JSON 样例：**

```json
{
  "showapi_res_body": {
    "task_id": "6aa8e74f3c51f23f0c033966-1790000000-a3f5e8",
    "final_prompt": "商业级电商摄影：模特身着新上传连衣裙自然站立，浅灰色纯色影棚背景，柔光箱主光+左侧45度补光，突出面料垂坠感与剪裁细节，移除原图中原有商品，画面构图留白便于详情页排版，8K高清质感",
    "final_image_url": "https://oss.showapi.com/workflow/generated/ecom_product_image_result.png"
  },
  "showapi_res_code": 0,
  "showapi_fee_num": 1
}
```

## 资源索引
- [scripts/execute_task.py](scripts/execute_task.py)：异步提交电商商品图合成任务（真实调用时使用）
- [scripts/query_task.py](scripts/query_task.py)：轮询查询异步任务结果（真实调用时使用）

## 响应数据结构
### 1. 异步任务提交响应
```json
{
  "showapi_res_body": {
    "task_id": "唯一任务ID",
    "status": "pending",
    "msg": "任务已提交，正在异步处理中"
  },
  "showapi_res_code": 0,
  "showapi_fee_num": 1
}
```

### 2. 任务查询响应（单轮轮询返回数据，需实时同步给用户）
```json
{
  "showapi_res_body": {
    "task_id": "生图任务的唯一标识",
    "final_prompt": "融合构图规则与视觉解析结果后生成的最终提示词",
    "final_image_url": "最终生成的具有商业摄影质感的电商商品图访问地址"
  },
  "showapi_res_code": 0,
  "showapi_fee_num": 1
}
```

> 说明：任务处理中时，单轮轮询可能仅返回任务状态信息；任务完成后（SUCCEEDED）返回上述完整结果字段。

## 注意事项
1. images 与 prompt 均为必填项。prompt 需清晰描述创作要求、场景、风格、视觉方向及文字需求；images 支持标准 Base64 编码字符串或普通 URL（本地文件路径会在脚本内自动转为 Base64）。
2. 所有任务**强制异步执行**，提交后仅返回 task_id，需配合 query_task.py 轮询获取结果。
3. 轮询查询过程中，**每次获取接口返回数据后，立即将主要内容反馈给用户**。
4. 输出比例 aspect_ratio 可选 1:1、3:4、4:3、16:9、9:16，默认 1:1；建议根据用途选择（详情页竖版 3:4、主图 1:1、Banner 16:9）。
5. 生图任务耗时与素材复杂度相关，轮询超时上限约 1200 秒（间隔 5 秒），请耐心等待至任务完成。
6. 技能会自动识别并移除人物原图中的原商品，避免商品残留；建议上传清晰、主体明确的图片以获得最佳合成效果。
7. 计费说明：本技能预估计费约 0.22/次（实际计费按输出内容消耗 token 多少有所浮动），以平台账单为准。
8. **模拟运行说明**：无 appKey 时系统自动触发模拟调用，一次性返回完整 JSON 结果，不经过 execute_task.py 和 query_task.py，结果仅作效果预览，非真实生成内容。如需真实调用，请通过手机验证获取 AppKey 并配置。