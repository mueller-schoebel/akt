import { describe, it, expect, vi } from 'vitest'
import { render, screen, fireEvent } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { Button, Popconfirm, Space, Tooltip } from 'antd'
import { DeleteOutlined, KeyOutlined } from '@ant-design/icons'
import { withActionTooltips } from './withActionTooltips'

describe('withActionTooltips', () => {
  it('wraps a labelled icon-only button so hover shows its aria-label', async () => {
    render(
      <>{withActionTooltips(<Button type="text" icon={<KeyOutlined />} aria-label="Passwort" />)}</>
    )
    await userEvent.hover(screen.getByRole('button', { name: 'Passwort' }))
    expect(await screen.findByRole('tooltip')).toHaveTextContent('Passwort')
  })

  it('descends into fragments and Space, keeping click handlers', () => {
    const onClick = vi.fn()
    render(
      <>
        {withActionTooltips(
          <Space>
            <>
              <Button type="text" icon={<KeyOutlined />} aria-label="Eins" onClick={onClick} />
              {false}
              <Button type="text" icon={<KeyOutlined />} title="Zwei" />
            </>
          </Space>
        )}
      </>
    )
    fireEvent.click(screen.getByRole('button', { name: 'Eins' }))
    expect(onClick).toHaveBeenCalledTimes(1)
    expect(screen.getByRole('button', { name: 'Zwei' })).toBeInTheDocument()
  })

  it('wraps a Popconfirm around a labelled icon button without breaking confirmation', async () => {
    const onConfirm = vi.fn()
    render(
      <>
        {withActionTooltips(
          <Popconfirm title="Sicher?" onConfirm={onConfirm} okText="Ja">
            <Button type="text" danger icon={<DeleteOutlined />} aria-label="Löschen" />
          </Popconfirm>
        )}
      </>
    )
    fireEvent.click(screen.getByRole('button', { name: 'Löschen' }))
    fireEvent.click(await screen.findByRole('button', { name: 'Ja' }))
    expect(onConfirm).toHaveBeenCalledTimes(1)
  })

  it('leaves unlabelled buttons, text buttons and existing tooltips untouched', () => {
    const nodes = [
      <Button key="a" type="text" icon={<KeyOutlined />} />,
      <Button key="b" icon={<KeyOutlined />}>
        Speichern
      </Button>,
      <Tooltip key="c" title="schon da">
        <Button type="text" icon={<KeyOutlined />} aria-label="Bereits" />
      </Tooltip>,
    ]
    const result = withActionTooltips(nodes) as React.ReactElement[]
    expect(result[0]).toBe(nodes[0])
    expect(result[1]).toBe(nodes[1])
    expect(result[2]).toBe(nodes[2])
  })

  it('passes through null and plain text', () => {
    expect(withActionTooltips(null)).toBeNull()
    expect(withActionTooltips('x')).toBe('x')
  })
})
