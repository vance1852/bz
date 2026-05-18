import React, { useState, useEffect } from 'react'
import {
  List,
  Card,
  Button,
  Image,
  Tag,
  Space,
  Typography,
  Pagination,
  Empty,
  message,
  Popconfirm
} from 'antd'
import {
  DownloadOutlined,
  ReloadOutlined,
  CalendarOutlined,
  UserOutlined,
  FileOutlined
} from '@ant-design/icons'
import { api } from '../services/api'

const { Text, Title } = Typography

export default function History() {
  const [loading, setLoading] = useState(false)
  const [history, setHistory] = useState([])
  const [page, setPage] = useState(1)
  const [total, setTotal] = useState(0)
  const perPage = 10

  const fetchHistory = async (currentPage = 1) => {
    setLoading(true)
    try {
      const response = await api.getHistory(currentPage, perPage)
      const data = response.data
      if (data.success) {
        setHistory(data.data)
        setTotal(data.total)
        setPage(currentPage)
      }
    } catch (error) {
      message.error('获取历史记录失败')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    fetchHistory()
  }, [])

  const handleDownload = (item) => {
    api.downloadFile(item.id)
  }

  const formatFileSize = (bytes) => {
    if (!bytes) return '未知'
    if (bytes < 1024) return bytes + ' B'
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB'
    if (bytes < 1024 * 1024 * 1024) return (bytes / (1024 * 1024)).toFixed(1) + ' MB'
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + ' GB'
  }

  const formatDuration = (seconds) => {
    if (!seconds) return '未知'
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  return (
    <div>
      <Card className="video-card">
        <Title level={4} style={{ marginBottom: '16px' }}>
          <FileOutlined style={{ marginRight: '8px', color: '#1890ff' }} />
          下载历史
          <Text type="secondary" style={{ fontSize: '14px', marginLeft: '12px' }}>
            共 {total} 条记录
          </Text>
        </Title>

        {history.length === 0 && !loading ? (
          <Empty
            description="暂无下载记录"
            style={{ padding: '60px 0' }}
          />
        ) : (
          <List
            loading={loading}
            dataSource={history}
            renderItem={(item) => (
              <List.Item key={item.id} className="history-item">
                <Card size="small" style={{ width: '100%', border: 'none', padding: 0 }}>
                  <div style={{ display: 'flex', gap: '16px', alignItems: 'flex-start' }}>
                    <div style={{ flexShrink: 0 }}>
                      <Image
                        src={item.cover_url}
                        alt={item.title}
                        width={160}
                        height={90}
                        style={{ objectFit: 'cover', borderRadius: '4px' }}
                        fallback="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='90' viewBox='0 0 160 90'%3E%3Crect fill='%23f0f0f0' width='160' height='90'/%3E%3Ctext fill='%23999' font-family='sans-serif' font-size='14' x='50%25' y='50%25' dominant-baseline='middle' text-anchor='middle'%3E无封面%3C/text%3E%3C/svg%3E"
                      />
                    </div>
                    <div style={{ flex: 1, minWidth: 0 }}>
                      <Title level={5} style={{ marginBottom: '8px', fontSize: '16px' }}>
                        {item.title}
                      </Title>
                      <Space wrap style={{ marginBottom: '12px' }}>
                        <Tag color="blue">{item.quality}</Tag>
                        <Tag color="green">{formatFileSize(item.file_size)}</Tag>
                        <Tag color="orange">时长: {formatDuration(item.duration)}</Tag>
                      </Space>
                      <Space wrap style={{ marginBottom: '12px' }}>
                        <Text type="secondary">
                          <UserOutlined style={{ marginRight: '4px' }} />
                          {item.up_name || '未知UP主'}
                        </Text>
                        <Text type="secondary">
                          <CalendarOutlined style={{ marginRight: '4px' }} />
                          {item.created_at}
                        </Text>
                      </Space>
                      <Text type="secondary" style={{ display: 'block', marginBottom: '12px', fontSize: '12px' }}>
                        链接: {item.video_url}
                      </Text>
                      <Space>
                        <Button
                          type="primary"
                          icon={<DownloadOutlined />}
                          onClick={() => handleDownload(item)}
                          size="small"
                        >
                          下载文件
                        </Button>
                        <Popconfirm
                          title="确定要重新下载此视频吗？"
                          description="将使用相同的清晰度重新下载"
                          onConfirm={() => {
                            message.info('请返回首页粘贴链接重新下载')
                          }}
                          okText="确定"
                          cancelText="取消"
                        >
                          <Button
                            icon={<ReloadOutlined />}
                            size="small"
                          >
                            重新下载
                          </Button>
                        </Popconfirm>
                      </Space>
                    </div>
                  </div>
                </Card>
              </List.Item>
            )}
          />
        )}

        {total > perPage && (
          <div style={{ textAlign: 'center', marginTop: '24px' }}>
            <Pagination
              current={page}
              pageSize={perPage}
              total={total}
              onChange={fetchHistory}
              showSizeChanger={false}
            />
          </div>
        )}
      </Card>
    </div>
  )
}
