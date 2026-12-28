# Customer Frontend - Troubleshooting

## Common issues

1. `response.data` undefined
   - Fix: `apiService.get()` returns payload directly.

2. `message.error` warning
   - Use Ant Design `<App>` wrapper from `antd`.

3. TypeScript cast errors
   - Use `as unknown as` for transformed API payloads.

4. Search too many requests
   - Add 500ms debounce in `useEffect`.
