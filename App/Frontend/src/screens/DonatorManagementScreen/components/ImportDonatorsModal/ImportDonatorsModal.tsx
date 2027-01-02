/* eslint-disable jsdoc/require-jsdoc, max-lines */
/**
 * ImportDonatorsModal Component
 * Upload an xlsx workbook, preview the parsed donators/items, then commit the selection.
 */

import { useState } from 'react'
import { useTranslation } from 'react-i18next'
import { Modal, Upload, InputNumber, Button, Table, Tag, Space, Typography, App } from 'antd'
import { InboxOutlined } from '@ant-design/icons'
import type { UploadFile, UploadProps } from 'antd'
import type { ColumnsType } from 'antd/lib/table'
import { HelpTooltip } from '@components/HelpTooltip'
import donatorImportService from '@shared/services/donatorImport/donatorImportService'
import type { DraftDonator, DraftItem } from '@shared/types/donatorImport'
import { translateApiError } from '@shared/utils'
import { useDiscardGuard } from '@shared/hooks/useDiscardGuard'

const { Dragger } = Upload
const { Text } = Typography

/** One flattened preview row: one item, with its parent donator's name attached. */
interface PreviewRow {
  key: string
  donatorIndex: number
  itemIndex: number
  donatorName: string
  /** True if the parent donator's name exceeds the backend's length limit. */
  donatorNameTooLong: boolean
  item: DraftItem
}

interface ImportDonatorsModalProps {
  open: boolean
  onCancel: () => void
  onImported: () => void
}

/**
 * ImportDonatorsModal - Upload/preview/commit flow for the Excel donator import.
 * @param props - Component props.
 * @param props.open - Whether the modal is visible.
 * @param props.onCancel - Called when the user cancels or closes the modal.
 * @param props.onImported - Called after a successful commit, so the caller can reload its list.
 * @returns The import modal.
 */
export function ImportDonatorsModal({ open, onCancel, onImported }: ImportDonatorsModalProps) {
  const { t } = useTranslation('shared')
  const { message } = App.useApp()

  const [file, setFile] = useState<File | null>(null)
  const [year, setYear] = useState<number>(new Date().getFullYear())
  const [draftDonors, setDraftDonors] = useState<DraftDonator[] | null>(null)
  const [selectedKeys, setSelectedKeys] = useState<string[]>([])
  const [previewLoading, setPreviewLoading] = useState(false)
  const [commitLoading, setCommitLoading] = useState(false)

  const reset = () => {
    setFile(null)
    setDraftDonors(null)
    setSelectedKeys([])
  }

  const handleCancel = () => {
    reset()
    onCancel()
  }

  const uploadProps: UploadProps = {
    accept: '.xlsx',
    maxCount: 1,
    beforeUpload: (uploadFile: UploadFile) => {
      // antd types the argument as UploadFile, but at runtime beforeUpload
      // receives the raw browser File (RcFile extends File) — the double cast
      // is needed because UploadFile and File don't structurally overlap.
      setFile(uploadFile as unknown as File)
      return false
    },
    onRemove: () => setFile(null),
  }

  // A chosen file or a loaded preview would be lost.
  const { requestClose } = useDiscardGuard({
    open,
    onDiscard: handleCancel,
    dirty: !!file || !!draftDonors,
  })

  const handlePreview = async () => {
    if (!file) {
      message.error(t('donators.import.no_file_error'))
      return
    }
    setPreviewLoading(true)
    try {
      const donors = await donatorImportService.preview(file)
      setDraftDonors(donors)
      const rows = flattenRows(donors)
      setSelectedKeys(rows.map((r) => r.key))
    } catch (error: unknown) {
      message.error(translateApiError(error, t('donators.import.preview_error')))
    } finally {
      setPreviewLoading(false)
    }
  }

  const handleCommit = async () => {
    if (!draftDonors) return
    setCommitLoading(true)
    try {
      const selectedDonors = buildSelectedDonors(draftDonors, selectedKeys)
      const result = await donatorImportService.commit(selectedDonors, year)
      message.success(
        t('donators.import.commit_success', {
          donators: result.donators_created,
          items: result.items_created,
        })
      )
      reset()
      onImported()
    } catch (error: unknown) {
      message.error(translateApiError(error, t('donators.import.commit_error')))
    } finally {
      setCommitLoading(false)
    }
  }

  const rows: PreviewRow[] = draftDonors ? flattenRows(draftDonors) : []

  const columns: ColumnsType<PreviewRow> = [
    { title: t('donators.import.column_donator'), dataIndex: 'donatorName', key: 'donator' },
    {
      title: (
        <>
          {t('donators.import.column_item')} <HelpTooltip helpKey="help.donators.importBadges" />
        </>
      ),
      key: 'item',
      render: (_, row) => (
        <Space orientation="vertical" size={0}>
          <Text>{row.item.name}</Text>
          {row.item.value_missing && (
            <Tag color="orange">{t('donators.import.value_missing_badge')}</Tag>
          )}
          {row.item.quantity_missing && (
            <Tag color="orange">{t('donators.import.quantity_missing_badge')}</Tag>
          )}
          {row.item.range_invalid && (
            <Tag color="orange">{t('donators.import.range_invalid_badge')}</Tag>
          )}
          {(row.item.name_too_long || row.donatorNameTooLong) && (
            <Tag color="red">{t('donators.import.name_too_long_badge')}</Tag>
          )}
          {row.item.merged_row_count > 1 && (
            <Tag color="blue">
              {t('donators.import.merged_badge', { count: row.item.merged_row_count })}
            </Tag>
          )}
        </Space>
      ),
    },
    {
      title: t('donators.import.column_quantity'),
      key: 'quantity',
      render: (_, row) => row.item.quantity,
    },
    {
      title: t('donators.import.column_unit_price'),
      key: 'unit_price',
      render: (_, row) => row.item.unit_price.toFixed(2),
    },
  ]

  return (
    <Modal
      title={t('donators.import.modal_title')}
      open={open}
      onCancel={requestClose}
      width={800}
      footer={null}
      destroyOnHidden
    >
      {!draftDonors && (
        <Space orientation="vertical" style={{ width: '100%' }} size="middle">
          <Dragger {...uploadProps} data-testid="import-file-input">
            <p className="ant-upload-drag-icon">
              <InboxOutlined />
            </p>
            <p className="ant-upload-text">{t('donators.import.upload_hint')}</p>
          </Dragger>
          <Space>
            <Text type="secondary">{t('donators.import.format_label')}</Text>
            <HelpTooltip helpKey="help.donators.importFile" />
          </Space>
          <Space>
            <Text>{t('donators.import.year_label')}</Text>
            <HelpTooltip helpKey="help.donators.importYear" />
            <InputNumber value={year} onChange={(v) => setYear(v ?? new Date().getFullYear())} />
          </Space>
          <Space>
            <Button onClick={requestClose}>{t('donators.import.cancel_button')}</Button>
            <Button type="primary" loading={previewLoading} onClick={handlePreview}>
              {t('donators.import.preview_button')}
            </Button>
          </Space>
        </Space>
      )}

      {draftDonors && (
        <Space orientation="vertical" style={{ width: '100%' }} size="middle">
          <Text>
            {t('donators.import.selected_count', {
              selected: selectedKeys.length,
              total: rows.length,
            })}
          </Text>
          <Table<PreviewRow>
            rowKey="key"
            columns={columns}
            dataSource={rows}
            pagination={false}
            rowSelection={{
              selectedRowKeys: selectedKeys,
              onChange: (keys) => setSelectedKeys(keys as string[]),
            }}
            scroll={{ x: 'max-content', y: 400 }}
          />
          <Space>
            <Button onClick={requestClose}>{t('donators.import.cancel_button')}</Button>
            <Button
              type="primary"
              loading={commitLoading}
              disabled={selectedKeys.length === 0}
              onClick={handleCommit}
            >
              {t('donators.import.commit_button')}
            </Button>
          </Space>
        </Space>
      )}
    </Modal>
  )
}

/**
 * Flattens draft donors' items into one row per item, keyed for Table/rowSelection.
 * @param donors - The draft donors returned by `preview()`.
 * @returns One flattened row per draft item.
 */
function flattenRows(donors: DraftDonator[]): PreviewRow[] {
  const rows: PreviewRow[] = []
  donors.forEach((donator, donatorIndex) => {
    donator.items.forEach((item, itemIndex) => {
      rows.push({
        key: `${donatorIndex}-${itemIndex}`,
        donatorIndex,
        itemIndex,
        donatorName: donator.name,
        donatorNameTooLong: Boolean(donator.name_too_long),
        item,
      })
    })
  })
  return rows
}

/**
 * Rebuilds a DraftDonator[] containing only the items whose row key is in selectedKeys, dropping donators left with none.
 * @param donors - The full set of draft donors from `preview()`.
 * @param selectedKeys - The row keys the user left checked in the preview table.
 * @returns Only the selected donors/items, ready to send to `commit()`.
 */
function buildSelectedDonors(donors: DraftDonator[], selectedKeys: string[]): DraftDonator[] {
  const selected = new Set(selectedKeys)
  return donors
    .map((donator, donatorIndex) => ({
      ...donator,
      items: donator.items.filter((_, itemIndex) => selected.has(`${donatorIndex}-${itemIndex}`)),
    }))
    .filter((donator) => donator.items.length > 0)
}
