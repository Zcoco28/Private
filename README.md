# 智能客服工单分类系统

基于 FastAPI、Vue 3 和本地 Ollama 大模型实现的智能客服工单分类项目。本仓库是智能客服系统第一阶段成果，重点实现工单创建、AI 自动分类、任务分流和人工修正闭环。

## 已完成功能

- 用户登录与身份认证
- 客服工单创建、查询和分页展示
- 根据文本复杂度选择轻量模型或主模型
- 本地 Ollama 工单分类
- 分类任务状态查询和失败保护
- 人工修正分类结果并保留审计记录
- 中文登录界面和客服工作台
- 本机及可信局域网访问
- 后端 pytest、前端 Vitest 自动化测试

意图识别、知识库分类和用户反馈分析属于后续开发模块。

## 技术栈

- 前端：Vue 3、TypeScript、Vite、Element Plus、Pinia、Axios
- 后端：FastAPI、SQLAlchemy、Alembic、SQLite
- 大模型：Ollama、Qwen2 0.5B、Qwen2.5 7B
- 测试：pytest、Vitest、Vue Test Utils

## 项目结构

```text
backend/      FastAPI 后端、数据库迁移和后端测试
frontend/     Vue 3 前端和前端测试
scripts/      演示数据初始化脚本
docs/         中文运行指南和项目学习文档
.env.example  安全配置示例
```

## 环境要求

- Windows 10/11
- Conda 环境 `fastapi_env`，Python 3.11 或更高版本
- Node.js 与 npm
- Ollama
- 本地模型 `qwen2:0.5b` 和 `qwen2.5:7b`

## 1. 准备 Ollama

```powershell
ollama pull qwen2:0.5b
ollama pull qwen2.5:7b
ollama list
```

请保持 Ollama 在本机运行，不要将 `11434` 端口开放到公网。

## 2. 启动后端

打开第一个 PowerShell，进入项目根目录后执行：

```powershell
conda activate fastapi_env
cd backend
Copy-Item ..\.env.example .env
```

打开 `backend\.env`，把 `JWT_SECRET` 修改为自己生成的、至少 32 位的随机字符串。该文件已被 `.gitignore` 忽略，不要上传。

继续执行：

```powershell
python -m pip install -e ".[dev]"
python -m alembic upgrade head
python scripts\create_admin.py --username admin
python -m uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

创建管理员时密码采用隐藏输入，不会写入命令历史。后端接口文档：`http://127.0.0.1:8000/docs`。

## 3. 启动前端

打开第二个 PowerShell，进入项目根目录后执行：

```powershell
cd frontend
npm.cmd ci
npm.cmd run dev
```

浏览器打开 `http://127.0.0.1:5173`，使用刚才创建的管理员账号登录。

开发环境中，Vite 会把浏览器的 `/api` 请求代理到本机后端 `http://localhost:8000`。配置约定如下：Vite proxies browser requests under `/api`，因此通常不需要让局域网设备直接访问后端端口。

## 4. 运行测试

后端测试不需要启动 Ollama：

```powershell
conda activate fastapi_env
cd backend
python -m pytest -v
```

前端测试和构建：

```powershell
cd frontend
npm.cmd ci
npm.cmd run test -- --run
npm.cmd run build
```

## 5. 局域网访问

前端默认监听 `0.0.0.0:5173`。在运行项目的电脑上执行 `ipconfig` 找到 IPv4 地址，同一可信局域网内的其他设备可访问：

```text
http://你的IPv4地址:5173
```

只在 Windows 防火墙的“专用网络”中允许前端端口访问，不要设置公网端口转发，也不要向局域网或公网开放 Ollama 的 `11434` 端口。

## 安全说明

- 不要提交 `backend/.env`、数据库文件或真实账号密码。
- 不要把示例 `JWT_SECRET` 用于实际部署。
- 数据库和模型都在本机运行；公开部署前需要重新设计认证、数据库和网络安全方案。
- 更完整的运行说明见 [docs/第一阶段运行指南.md](docs/第一阶段运行指南.md)。

