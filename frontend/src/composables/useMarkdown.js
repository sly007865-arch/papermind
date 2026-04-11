/**
 * Markdown 渲染 composable
 * 使用 markdown-it 实现学术风格的 Markdown 渲染
 * 支持三线表、代码高亮、学术卡片等样式
 */
import MarkdownIt from 'markdown-it'

// 创建 markdown-it 实例，配置选项
const md = new MarkdownIt({
  html: false,        // 禁用 HTML 标签
  xhtmlOut: false,
  breaks: false,      // 禁用自动换行
  linkify: true,      // 自动转换链接
  typographer: true,  // 启用排版优化
  highlight: function (str, lang) {
    return `<pre class="code-block"><code>${str}</code></pre>`
  }
})

// 模块标题到图标的映射
const moduleIcons = {
  // 研究型论文模块
  '核心洞察': 'FileText',
  '概念对齐与术语表': 'BookOpen',
  '研究动机与问题定义': 'Lightbulb',
  '核心方法论重构': 'FlaskConical',
  '实验设计与实证数据': 'BarChart3',
  '局限性与科研启发': 'Flag',
  // 综述型论文模块
  '综述边界与核心议题': 'Target',
  '领域发展脉络图': 'GitBranch',
  '核心分类学与流派对比': 'Layers',
  '当前核心挑战与瓶颈': 'AlertCircle',
  '黄金研究方向研判': 'Compass',
  // 通用标题
  '背景': 'Info',
  '方法': 'Settings',
  '数据': 'Database',
  '讨论': 'MessageSquare',
  '参考文献': 'BookMarked'
}

// 将模块名转换为图标组件名
export function getModuleIcon(title) {
  return moduleIcons[title] || 'FileText'
}

/**
 * 渲染 Markdown 为 HTML
 * 包含完整的 HTML 过滤和三线表转换
 */
export function renderMarkdown(content) {
  if (!content) return ''

  // 预处理：保护代码块内容不被转换
  const codeBlocks = []
  let processed = content.replace(/```[\s\S]*?```/g, (match) => {
    codeBlocks.push(match)
    return `__CODE_BLOCK_${codeBlocks.length - 1}__`
  })

  // 使用 markdown-it 渲染
  let html = md.render(processed)

  // 还原代码块
  codeBlocks.forEach((block, i) => {
    html = html.replace(`<p>__CODE_BLOCK_${i}__</p>`, block)
  })

  // 后处理
  html = filterDangerousTags(html)
  html = convertToThreeLineTable(html)

  return html
}

/**
 * 过滤危险的 HTML 标签
 * 防止 XSS 攻击，同时移除会导致布局问题的标签
 */
function filterDangerousTags(html) {
  // 危险标签列表
  const dangerousTags = [
    'script', 'style', 'select', 'option', 'form', 'input',
    'button', 'iframe', 'object', 'embed', 'link', 'meta'
  ]

  let filtered = html

  dangerousTags.forEach(tag => {
    // 移除标签及其内容
    const regex = new RegExp(`<${tag}[^>]*>[\\s\\S]*?</${tag}>`, 'gi')
    filtered = filtered.replace(regex, '')
    // 移除自闭合标签
    const selfClosingRegex = new RegExp(`<${tag}[^>]*>`, 'gi')
    filtered = filtered.replace(selfClosingRegex, '')
  })

  return filtered
}

/**
 * 将表格转换为学术标准的三线表格式
 */
function convertToThreeLineTable(html) {
  // 匹配表格的正则
  const tableRegex = /<table>([\s\S]*?)<\/table>/g

  return html.replace(tableRegex, (match, tableContent) => {
    // 检查是否已经有三线表类名
    if (match.includes('three-line-table')) {
      return match
    }

    // 提取表头内容
    const theadMatch = tableContent.match(/<thead>([\s\S]*?)<\/thead>/)
    const tbodyMatch = tableContent.match(/<tbody>([\s\S]*?)<\/tbody>/)

    let thead = theadMatch ? theadMatch[1] : ''
    let tbody = tbodyMatch ? tbodyMatch[1] : ''

    // 清理 th 和 td 中的内部表格结构
    thead = cleanTableCells(thead)
    tbody = cleanTableCells(tbody)

    // 构建三线表
    return `<table class="three-line-table">
      <thead>${thead}</thead>
      <tbody>${tbody}</tbody>
    </table>`
  })
}

/**
 * 清理表格单元格中的嵌套标签
 */
function cleanTableCells(content) {
  // 移除内部的小表格
  content = content.replace(/<table[\s\S]*?<\/table>/g, '')
  // 清理多余的段落标签
  content = content.replace(/<p>\s*<\/p>/g, '')
  return content
}

/**
 * 为 HTML 中的标题添加图标
 */
function addIconsToHeadings(html) {
  const headingRegex = /<h([2-4])>(.*?)<\/h\1>/gi

  return html.replace(headingRegex, (match, level, text) => {
    // 清理可能的 HTML 标签获取纯文本
    const cleanText = text.replace(/<[^>]+>/g, '').trim()

    // 查找匹配的图标
    let iconName = 'FileText'
    for (const [key, value] of Object.entries(moduleIcons)) {
      if (cleanText.includes(key)) {
        iconName = value
        break
      }
    }

    const iconSvg = getIconSvg(iconName)

    return `<h${level} class="academic-heading"><span class="heading-icon">${iconSvg}</span>${text}</h${level}>`
  })
}

/**
 * 获取图标的 SVG 字符串
 */
export function getIconSvg(name) {
  const icons = {
    'FileText': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" y1="13" x2="8" y2="13"/><line x1="16" y1="17" x2="8" y2="17"/><line x1="10" y1="9" x2="8" y2="9"/></svg>',
    'BookOpen': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>',
    'Lightbulb': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/></svg>',
    'FlaskConical': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2v6l2.5 5H17.5L15 16v6l-2.5-5H7.5L10 8V2"/><path d="M5 8h14"/></svg>',
    'BarChart3': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M3 3v18h18"/><path d="M18 17V9"/><path d="M13 17V5"/><path d="M8 17v-3"/></svg>',
    'Flag': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 15s1-1 4-1 5 2 8 2 4-1 4-1V3s-1 1-4 1-5-2-8-2-4 1-4 1z"/><line x1="4" y1="22" x2="4" y2="15"/></svg>',
    'Target': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><circle cx="12" cy="12" r="6"/><circle cx="12" cy="12" r="2"/></svg>',
    'GitBranch': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="6" y1="3" x2="6" y2="15"/><circle cx="18" cy="6" r="3"/><circle cx="6" cy="18" r="3"/><path d="M18 9a9 9 0 0 1-9 9"/></svg>',
    'AlertCircle': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="8" x2="12" y2="12"/><line x1="12" y1="16" x2="12.01" y2="16"/></svg>',
    'Compass': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    'Info': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><line x1="12" y1="16" x2="12" y2="12"/><line x1="12" y1="8" x2="12.01" y2="8"/></svg>',
    'Settings': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12.22 2h-.44a2 2 0 0 0-2 2v.18a2 2 0 0 1-1 1.73l-.43.25a2 2 0 0 1-2 0l-.15-.08a2 2 0 0 0-2.73.73l-.22.38a2 2 0 0 0 .73 2.73l.15.1a2 2 0 0 1 1 1.72v.51a2 2 0 0 1-1 1.74l-.15.09a2 2 0 0 0-.73 2.73l.22.38a2 2 0 0 0 2.73.73l.15-.08a2 2 0 0 1 2 0l.43.25a2 2 0 0 1 1 1.73V20a2 2 0 0 0 2 2h.44a2 2 0 0 0 2-2v-.18a2 2 0 0 1 1-1.73l.43-.25a2 2 0 0 1 2 0l.15.08a2 2 0 0 0 2.73-.73l.22-.39a2 2 0 0 0-.73-2.73l-.15-.08a2 2 0 0 1-1-1.74v-.5a2 2 0 0 1 1-1.74l.15-.09a2 2 0 0 0 .73-2.73l-.22-.38a2 2 0 0 0-2.73-.73l-.15.08a2 2 0 0 1-2 0l-.43-.25a2 2 0 0 1-1-1.73V4a2 2 0 0 0-2-2z"/><circle cx="12" cy="12" r="3"/></svg>',
    'Database': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5V19A9 3 0 0 0 21 19V5"/><path d="M3 12A9 3 0 0 0 21 12"/></svg>',
    'MessageSquare': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M21 15a2 2 0 0 1-2 2H7l-4 4V5a2 2 0 0 1 2-2h14a2 2 0 0 1 2 2z"/></svg>',
    'BookMarked': '<svg xmlns="http://www.w3.org/2000/svg" width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M4 19.5v-15A2.5 2.5 0 0 1 6.5 2H20v20H6.5a2.5 2.5 0 0 1 0-5H20"/><path d="M8 11h8"/><path d="M8 7h6"/></svg>'
  }

  return icons[name] || icons['FileText']
}

// 导出 markdown-it 实例以供高级用法
export { md }
