#!/usr/bin/env node
/**
 * Script to check that markdown files in Docs folder do not exceed 200 lines.
 *
 * Usage: node scripts/check-markdown-lengths.js
 *
 * To mark a file as exception (ignore the 200-line limit),
 * add 'MAX_LINES_IGNORE' anywhere in the first 5 lines of the file.
 */

import fs from 'fs'
import path from 'path'
import { fileURLToPath } from 'url'
import process from 'process'

const __dirname = path.dirname(fileURLToPath(import.meta.url))

const MAX_LINES = 200
const DOCS_PATH = path.join(__dirname, '../../../Docs')

function walkDir(dir, callback) {
  const files = fs.readdirSync(dir)

  files.forEach((file) => {
    const filePath = path.join(dir, file)
    const stat = fs.statSync(filePath)

    if (stat.isDirectory()) {
      walkDir(filePath, callback)
    } else if (stat.isFile() && file.endsWith('.md')) {
      callback(filePath)
    }
  })
}

function countLines(filePath) {
  try {
    const content = fs.readFileSync(filePath, 'utf-8')
    const lines = content.split('\n')
    return lines.length
  } catch (error) {
    console.error(`Error reading ${filePath}:`, error.message)
    return 0
  }
}

function shouldIgnoreFile(filePath) {
  try {
    const content = fs.readFileSync(filePath, 'utf-8')
    const firstFiveLines = content.split('\n').slice(0, 5).join('\n')
    return firstFiveLines.includes('MAX_LINES_IGNORE')
  } catch {
    return false
  }
}

function checkMarkdownFiles() {
  const tooLongFiles = []
  let checkedCount = 0

  if (!fs.existsSync(DOCS_PATH)) {
    console.error(`Error: Docs folder not found at ${DOCS_PATH}`)
    return 1
  }

  walkDir(DOCS_PATH, (file) => {
    if (shouldIgnoreFile(file)) {
      return
    }

    checkedCount++
    const lineCount = countLines(file)
    const relativePath = path.relative(DOCS_PATH, file)

    if (lineCount > MAX_LINES) {
      tooLongFiles.push({
        file: relativePath,
        lines: lineCount,
        excess: lineCount - MAX_LINES,
      })
    }
  })

  if (tooLongFiles.length === 0) {
    console.log(`✓ All ${checkedCount} markdown files are within ${MAX_LINES} line limit`)
    return 0
  }

  console.error(
    `\n❌ Found ${tooLongFiles.length} markdown file(s) exceeding ${MAX_LINES} lines:\n`
  )

  tooLongFiles.forEach(({ file, lines, excess }) => {
    console.error(`  ${file}`)
    console.error(`    Lines: ${lines} (+${excess} over limit)`)
  })

  console.error(`\n💡 Tip: Add 'MAX_LINES_IGNORE' to the first 5 lines to exclude a file.`)
  return 1
}

process.exit(checkMarkdownFiles())
