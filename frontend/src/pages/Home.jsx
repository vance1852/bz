import React, { useState, useEffect, useRef } from 'react'
import {
  Input,
  Button,
  Card,
  Row,
  Col,
  Tag,
  Progress,
  message,
  Space,
  Typography,
  Statistic,
  Descriptions,
  Image,
  Spin
} from 'antd'
import {
  SearchOutlined,
  DownloadOutlined,
  PlayCircleOutlined,
  EyeOutlined,
  LikeOutlined,
  StarOutlined,
  ShareAltOutlined
} from '@ant-design/icons'
import { api } from '../services/api'

const { Title, Text } = Typography

export default function Home() {
  const [url, setUrl] = useState('')
  const [parsing, setParsing] = useState(false)
  const [videoInfo, setVideoInfo] = useState(null)
  const [selectedQuality, setSelectedQuality] = useState(null)
  const [downloading, setDownloading] = useState(false)
  const [progress, setProgress] = useState(null)
  const [taskId, setTaskId] = useState(null)
  const progressIntervalRef = useRef(null)

  const parseVideo = async () => {
    if (!url.trim()) {
      message.warning('请输入B站视频链接')
      return
    }

    setParsing(true)
    setVideoInfo(null)
    setSelectedQuality(null)

    try {
      const response = await api.parseVideo(url.trim())
      const data = response.data
      if (data.success) {
        setVideoInfo(data)
        if (data.qualities && data.qualities.length > 0) {
          setSelectedQuality(data.qualities[0])
        }
        message.success('解析成功')
      } else {
        message.error(data.message || '解析失败')
      }
    } catch (error) {
      message.error(error.response?.data?.message || '解析失败，请稍后重试')
    } finally {
      setParsing(false)
    }
  }

  const startDownload = async () => {
    if (!videoInfo || !selectedQuality) {
      message.warning('请先解析视频并选择清晰度')
      return
    }

    setDownloading(true)
    setProgress(null)

    try {
      const response = await api.downloadVideo({
        bvid: videoInfo.bvid,
        cid: videoInfo.cid,
        title: videoInfo.title,
        quality_qn: selectedQuality.qn,
        quality_name: selectedQuality.name,
        cover_url: videoInfo.cover_url,
        up_name: videoInfo.up_name,
        duration: videoInfo.duration,
        video_url: videoInfo.video_url
      })

      const data = response.data
      if (data.success) {
        setTaskId(data.task_id)
        message.success('下载任务已开始')
        startProgressPolling(data.task_id)
      } else {
        message.error(data.message || '下载失败')
        setDownloading(false)
      }
    } catch (error) {
      message.error(error.response?.data?.message || '下载失败，请稍后重试')
      setDownloading(false)
    }
  }

  const startProgressPolling = (tid) => {
    if (progressIntervalRef.current) {
      clearInterval(progressIntervalRef.current)
    }

    progressIntervalRef.current = setInterval(async () => {
      try {
        const response = await api.getProgress(tid)
        const data = response.data
        setProgress(data)

        if (data.status === 'completed' || data.status === 'error') {
          clearInterval(progressIntervalRef.current)
          setDownloading(false)

          if (data.status === 'completed') {
            message.success('下载完成！')
            setVideoInfo(null)
            setUrl('')
          } else {
            message.error(data.message || '下载失败')
          }
        }
      } catch (error) {
        console.error('获取进度失败:', error)
      }
    }, 1000)
  }

  useEffect(() => {
    return () => {
      if (progressIntervalRef.current) {
        clearInterval(progressIntervalRef.current)
      }
    }
  }, [])

  const formatDuration = (seconds) => {
    if (!seconds) return '0:00'
    const mins = Math.floor(seconds / 60)
    const secs = seconds % 60
    return `${mins}:${secs.toString().padStart(2, '0')}`
  }

  const formatNumber = (num) => {
    if (!num) return '0'
    if (num >= 10000) {
      return (num / 10000).toFixed(1) + '万'
    }
    return num.toString()
  }

  const getOverallProgress = () => {
    if (!progress) return 0
    if (progress.status === 'completed') return 100
    if (progress.status === 'merging') return 95
    if (progress.status === 'downloading') {
      const videoProgress = progress.video?.percent || 0
      const audioProgress = progress.audio?.percent || 0
      return Math.round((videoProgress + audioProgress) / 2)
    }
    return 5
  }

  return (
    <div>
      <Card className="video-card">
        <Title level={4} style={{ marginBottom: '16px' }}>
          <PlayCircleOutlined style={{ marginRight: '8px', color: '#1890ff' }} />
          下载B站视频
        </Title>
        <Space.Compact style={{ width: '100%', marginBottom: '16px' }}>
          <Input
            size="large"
            placeholder="请输入B站视频链接，例如：https://www.bilibili.com/video/BV1xx411c7mu"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onPressEnter={parseVideo}
            disabled={parsing || downloading}
          />
          <Button
            type="primary"
            size="large"
            icon={<SearchOutlined />}
            onClick={parseVideo}
            loading={parsing}
            disabled={downloading}
          >
            解析
          </Button>
        </Space.Compact>

        {downloading && progress && (
          <div className="download-progress">
            <Card size="small" style={{ marginBottom: '16px' }}>
              <Space direction="vertical" style={{ width: '100%' }}>
                <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
                  <Text strong>{progress.message}</Text>
                  <Text type="secondary">{getOverallProgress()}%</Text>
                </div>
                <Progress percent={getOverallProgress()} status="active" />
                {progress.status === 'downloading' && (
                  <Row gutter={16}>
                    <Col span={12}>
                      <Text type="secondary">视频: {Math.round(progress.video?.percent || 0)}%</Text>
                      <Progress percent={progress.video?.percent || 0} size="small" />
                    </Col>
                    <Col span={12}>
                      <Text type="secondary">音频: {Math.round(progress.audio?.percent || 0)}%</Text>
                      <Progress percent={progress.audio?.percent || 0} size="small" />
                    </Col>
                  </Row>
                )}
              </Space>
            </Card>
          </div>
        )}

        {videoInfo && !downloading && (
          <div>
            <Card size="small" style={{ marginBottom: '16px' }}>
              <Row gutter={24}>
                <Col xs={24} sm={24} md={8} lg={6}>
                  <Image
                    src={videoInfo.cover_url}
                    alt={videoInfo.title}
                    className="cover-image"
                    style={{ width: '100%', height: 'auto', borderRadius: '4px' }}
                  />
                </Col>
                <Col xs={24} sm={24} md={16} lg={18}>
                  <Title level={5} style={{ marginBottom: '8px' }}>{videoInfo.title}</Title>
                  <Text type="secondary" style={{ display: 'block', marginBottom: '12px' }}>
                    UP主: {videoInfo.up_name} | 时长: {formatDuration(videoInfo.duration)}
                  </Text>
                  <div className="stat-item" style={{ marginBottom: '12px' }}>
                    <span><EyeOutlined /> {formatNumber(videoInfo.view_count)}</span>
                    <span><LikeOutlined /> {formatNumber(videoInfo.like_count)}</span>
                    <span><StarOutlined /> {formatNumber(videoInfo.favorite_count)}</span>
                    <span><ShareAltOutlined /> {formatNumber(videoInfo.share_count)}</span>
                  </div>
                </Col>
              </Row>
            </Card>

            <Card size="small" style={{ marginBottom: '16px' }}>
              <Text strong style={{ display: 'block', marginBottom: '12px' }}>选择清晰度:</Text>
              <Space wrap>
                {videoInfo.qualities.map((q) => (
                  <Tag
                    key={q.qn}
                    className="quality-tag"
                    color={selectedQuality?.qn === q.qn ? 'blue' : 'default'}
                    onClick={() => setSelectedQuality(q)}
                    style={{
                      padding: '8px 16px',
                      fontSize: '14px',
                      cursor: 'pointer',
                      borderRadius: '4px'
                    }}
                  >
                    {q.name} - {q.description}
                  </Tag>
                ))}
              </Space>
            </Card>

            <Button
              type="primary"
              size="large"
              icon={<DownloadOutlined />}
              onClick={startDownload}
              loading={downloading}
              block
            >
              下载视频 ({selectedQuality?.name || '请选择清晰度'})
            </Button>
          </div>
        )}

        {!videoInfo && !parsing && !downloading && (
          <div style={{ textAlign: 'center', padding: '40px 0', color: '#999' }}>
            <PlayCircleOutlined style={{ fontSize: '64px', marginBottom: '16px', opacity: 0.3 }} />
            <p>输入B站视频链接开始解析</p>
            <p style={{ fontSize: '12px', marginTop: '8px' }}>支持 bilibili.com/video/BVxxx 格式链接</p>
          </div>
        )}

        {parsing && (
          <div style={{ textAlign: 'center', padding: '40px 0' }}>
            <Spin size="large" />
            <p style={{ marginTop: '16px', color: '#999' }}>正在解析视频...</p>
          </div>
        )}
      </Card>
    </div>
  )
}
