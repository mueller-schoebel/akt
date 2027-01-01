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
  /** Search term the list starts with, e.g. from a shared link */
  initialSearch?: string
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
    initialSearch = '',
    handleCreate,
    handleSearch,
    t,
  } = props

  // Live search (AT-140): results update as the user types, debounced so we
  // don't fire a request per keystroke. Enter/the search button still
  // triggers immediately, skipping the debounce. An unchanged value is never
  // re-searched: on mount (also when StrictMode replays the effect) that would
  // only reset the page a shared link asked for.
  const [searchValue, setSearchValue] = useState(initialSearch)
  const debouncedSearchValue = useDebounce(searchValue, SEARCH_DEBOUNCE_MS)
  const lastDebouncedValue = useRef(initialSearch)

  useEffect(() => {
    if (lastDebouncedValue.current === debouncedSearchValue) return
    lastDebouncedValue.current = debouncedSearchValue
    handleSearch(debouncedSearchValue)
    // handleSearch intentionally excluded below: EntityList recreates it every render
    // (not memoized), so depending on it would re-fire this effect — and reset the page
    // back to 1 — on every unrelated parent re-render.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [debouncedSearchValue])

  /**
   * Searches at once (Enter or search button); the debounce then has nothing left to do.
   * @param value - Search term.
   */
  const submitSearch = (value: string) => {
    lastDebouncedValue.current = value
    handleSearch(value)
  }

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
          onSearch={submitSearch}
        />
        {customFilters && <div>{customFilters}</div>}
      </Space>
    </>
  )
}

export default EntityListHeader
