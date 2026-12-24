# Snail Life 博客维护说明

正式网站 <https://snailfrying-sxy.github.io/>
GitHub <https://github.com/snailfrying-sxy/snailfrying-sxy.github.io>

这是从旧博客已经发布的 54 篇文章恢复出来的静态站点项目。旧仓库的 hexo 分支只保留 README 和一份 Jekyll 主题配置，完整的 Hexo 原始工程未找回。当前项目采用 Python 静态生成器，源码可编辑、可完整重建，文章 URL 保持原样。

## Windows 快速开始

1. 安装 Python 3.11 或更新版本、Git 和 Chrome。可选安装 Node.js LTS 以使用 npm 命令。
2. 用 VS Code 打开本目录，在终端中执行以下命令。

    python -m pip install -r requirements.txt
    python scripts/site.py build
    python scripts/site.py check
    python scripts/site.py serve

浏览器访问 http://127.0.0.1:8080/。按 Ctrl+C 停止服务器。若端口被占用，执行 python scripts/site.py serve --port 8081。安装 Node.js 后也可运行 npm run build、npm run check、npm run dev。

## 目录

| 路径 | 用途 |
| --- | --- |
| source/_posts | 恢复的文章 HTML 正文 |
| source/posts.json | 文章标题、日期、摘要、分类、标签、固定网址 |
| source/legacy-routes.json | 旧路径保留列表 |
| _config.yml | 网站地址、标题、作者等配置，采用 YAML 1.2 兼容的 JSON 写法 |
| themes/snail-life/layout.html | 共用页面模板 |
| css/snail-redesign.css | 页面设计 |
| js/snail-search.js | 搜索、移动导航、公式渲染 |
| scripts/site.py | 建站、SEO 检查、预览、发布产物生成 |
| tests/check_site.py | Chrome 桌面和移动端冒烟测试 |
| public/ | 本地生成产物，已忽略，勿直接编辑 |
| 根目录的 index.html、文章、归档、分类等 | GitHub Pages 正式部署产物 |
| robots.txt、sitemap.xml、atom.xml、search-index.json | 自动生成 |

## 修改与发布

在 source/posts.json 修改一篇文章的 title 或 description，正文在对应的 source/_posts 文件。保留 url 不变，修改后合理更新 updated 日期。

运行 build、check、serve，检查页面、搜索、分页和手机显示。可选执行 python -m pip install playwright，然后 python tests/check_site.py 验证真实 Chrome 交互。

准备发布时运行 python scripts/site.py publish。这会重新生成 public，先检查，再刷新根目录的正式站点文件。查看 git status、git diff --stat 和 git diff，选择本次变更的文件提交。

使用协作者账号在练习分支提交，再开 Pull Request 合并到 master。当前 GitHub Pages 由 master 根目录部署。合并后查看 Actions 中 Pages 构建结果，访问正式站点验收。需要撤销已经发布的错误提交时，在自己的修复分支使用 git revert 后再发 PR。

封面照片来源：Unsplash，照片地址 https://images.unsplash.com/photo-1470770841072-f978cf4d019e 。KaTeX 许可文件在 assets/katex/LICENSE。
