import js from '@eslint/js'
import globals from 'globals'
import { defineConfig, globalIgnores } from 'eslint/config'
import tseslint from 'typescript-eslint'
import reactRefresh from 'eslint-plugin-react-refresh'
import reactHooks from 'eslint-plugin-react-hooks'
import react from 'eslint-plugin-react'
import jsdoc from 'eslint-plugin-jsdoc'
import i18next from 'eslint-plugin-i18next'

export default defineConfig([
  globalIgnores(['dist', 'coverage']),
  {
    // Lint only JS/JSX files here to avoid TypeScript parsing errors when
    // @typescript-eslint/parser is not installed in the environment used
    // by some contributors or CI runners. TypeScript projects can add a
    // dedicated ESLint config that includes the parser when available.
    files: ['**/*.{js,jsx}'],
    extends: [js.configs.recommended],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
      sourceType: 'module',
    },
    rules: {},
  },
  {
    files: ['**/*.{ts,tsx}'],
    extends: [
      js.configs.recommended,
      ...tseslint.configs.recommended,
      react.configs.flat.recommended,
      react.configs.flat['jsx-runtime'],
      jsdoc.configs['flat/recommended-typescript'],
    ],
    languageOptions: {
      ecmaVersion: 2020,
      globals: globals.browser,
      sourceType: 'module',
      parser: tseslint.parser,
    },
    plugins: {
      'react-refresh': reactRefresh,
      'react-hooks': reactHooks,
      jsdoc: jsdoc,
    },
    settings: {
      // Pinned explicitly: 'detect' triggers eslint-plugin-react's version-probing code
      // path, which calls a context API ESLint 10's flat-config runtime removed.
      react: { version: '19.2.8' },
    },
    rules: {
      'max-lines': ['error', 200],
      'react-refresh/only-export-components': 'warn',
      'react-hooks/rules-of-hooks': 'error',
      'react-hooks/exhaustive-deps': 'error',
      // TypeScript already validates prop types; this rule is redundant and noisy here.
      'react/prop-types': 'off',
      // Crashes under ESLint 10's flat-config runtime (eslint-plugin-react's React-version
      // detection calls a removed context API) and is redundant for named function components.
      'react/display-name': 'off',
      'react/no-array-index-key': 'error',
      // JSDoc enforcement for exported functions and components
      'jsdoc/require-jsdoc': [
        'error',
        {
          contexts: [
            'ExportNamedDeclaration > FunctionDeclaration',
            'ExportNamedDeclaration > const > ArrowFunctionExpression',
            'ExportNamedDeclaration > TSInterfaceDeclaration',
            'ExportNamedDeclaration > TSTypeAliasDeclaration',
          ],
          require: {
            ArrowFunctionExpression: true,
            ClassDeclaration: true,
            ClassExpression: true,
            FunctionDeclaration: true,
            FunctionExpression: false,
            MethodDefinition: true,
          },
        },
      ],
      'jsdoc/require-param': 'error',
      'jsdoc/require-param-type': 'off', // TypeScript types are in code
      'jsdoc/require-param-description': 'error',
      'jsdoc/require-returns': 'error',
      'jsdoc/require-returns-description': 'error',
      'jsdoc/require-returns-type': 'off', // TypeScript types are in code
      'jsdoc/no-types': 'off', // Allow type info in JSDoc for clarity
    },
  },
  {
    files: ['**/*.tsx'],
    plugins: {
      i18next: i18next,
    },
    rules: {
      'i18next/no-literal-string': 'error',
    },
  },
  {
    files: ['**/*.{test,spec}.{ts,tsx,js,jsx}', '**/tests/**/*.{ts,tsx,js,jsx}'],
    rules: {
      'max-lines': 'off',
      'jsdoc/require-jsdoc': 'off',
      'i18next/no-literal-string': 'off',
    },
  },
  {
    // Pure data files (changelog entries, API endpoint constants) that only ever grow.
    files: ['src/shared/changelog/changelogEntries.ts', 'src/shared/constants/api.ts'],
    rules: { 'max-lines': 'off' },
  },
])
