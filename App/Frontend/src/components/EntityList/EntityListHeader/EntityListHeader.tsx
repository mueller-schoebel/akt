import { useEffect, useRef, useState } from 'react'
import { Row, Col, Space, Button, Typography, Input } from 'antd'
import { PlusOutlined, SearchOutlined } from '@ant-design/icons'
import type { TFunction } from 'i18next'
import type { ReactNode } from 'react'
import { useDebounce } from '@shared/hooks'
import { styles } from '../EntityList.styles'

const SEARCH_DEBOUNCE_MS = 400

const { Title, Text } = Typography
const { Search } = Input

interface EntityListHeaderProps {
  icon?: ReactNode
  title: string
  description?: string | ((year?: number) => string)
  hideCreateButton?: boolean
  /** Whether the FAB has taken over the create action (mobile card mode), not raw viewport width */
  isMobileCardMode?: boolean
  entityNameSingular: string
  finalSearchPlaceholder?: string
  customFilters?: ReactNode
  currentYear?: number
  handleCreate: () => void
  handleSearch: (value: string) => void
  t: TFunction
}

/**
 * EntityListHeader - Presentation component rendering list headers and search bar.
 * @param props - Component props.
 * @returns React element.
 */
export function EntityListHeader(props: EntityListHeaderProps) {
  const {
    icon,
    title,
    description,
    hideCreateButton,
    isMobileCardMode,
    entityNameSingular,
    finalSearchPlaceholder,
    customFilters,
    currentYear,
    handleCreate,
    handleSearch,
    t,
  } = props

  // Live search (AT-140): results update as the user types, debounced so we
  // don't fire a request per keystroke. Enter/the search button still
  // triggers immediately, skipping the debounce. Skips the very first
  // debounced value (on mount) — the initial searchText is already empty,
  // so re-searching it would just be a wasted request.
  const [searchValue, setSearchValue] = useState('')
  const debouncedSearchValue = useDebounce(searchValue, SEARCH_DEBOUNCE_MS)
  const isFirstRender = useRef(true)

  useEffect(() => {
    if (isFirstRender.current) {
      isFirstRender.current = false
      return
    }
    handleSearch(debouncedSearchValue)
    // handleSearch intentionally excluded below: EntityList recreates it every render
    // (not memoized), so depending on it would re-fire this effect — and reset the page
    // back to 1 — on every unrelated parent re-render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearchValue])

  const renderDescription = function () {
    if (!description) return null
    if (typeof description === 'function') {
      return <Text type="secondary">{description(currentYear)}</Text>
    }
    return <Text type="secondary">{description}</Text>
  }

  return (
    <>
      <Row gutter={[16, 16]} style={styles.headerRow}>
        <Col flex="auto">
          <Space orientation="vertical" size={0}>
            <Title level={2} style={styles.title}>
              {icon && <span style={styles.titleIcon}>{icon}</span>}
              {title}
            </Title>
            {renderDescription()}
          </Space>
        </Col>
        {!hideCreateButton && !isMobileCardMode && (
          <Col>
            <Button type="primary" icon={<PlusOutlined />} size="large" onClick={handleCreate}>
              {t('entity_list.new_entity', { entity: entityNameSingular })}
            </Button>
          </Col>
        )}
      </Row>

      <Space orientation="vertical" size="middle" style={styles.contentSpace}>
        <Search
          placeholder={finalSearchPlaceholder}
          allowClear
          enterButton={<SearchOutlined />}
          size="large"
          value={searchValue}
          onChange={(e) => setSearchValue(e.target.value)}
          onSearch={handleSearch}
        />
        {customFilters && <div>{customFilters}</div>}
      </Space>
    </>
  )
}

export default EntityListHeader
