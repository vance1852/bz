import React, { useState, useEffect } from "react";
import {
  Table,
  Button,
  message,
  Typography,
  Tag,
  Space,
  Image,
  Modal,
  Progress,
  Spin,
} from "antd";
import {
  RedoOutlined,
  DownloadOutlined,
  HistoryOutlined,
} from "@ant-design/icons";
import {
  getHistory,
  redownload,
  getProgress,
  getDownloadUrl,
  proxyImageUrl,
} from "../utils/api";

const { Title } = Typography;

export default function HistoryPage() {
  const [records, setRecords] = useState([]);
  const [loading, setLoading] = useState(true);
  const [downloading, setDownloading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [currentTaskId, setCurrentTaskId] = useState(null);
  let pollRef = React.useRef(null);

  const fetchHistory = async () => {
    setLoading(true);
    try {
      const res = await getHistory();
      if (res.data.code === 0) {
        setRecords(res.data.data);
      }
    } catch {
      message.error("获取历史记录失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchHistory();
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const formatSize = (bytes) => {
    if (!bytes) return "-";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    if (bytes < 1024 * 1024 * 1024)
      return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + " GB";
  };

  const handleRedownload = async (record) => {
    setDownloading(true);
    setProgress(null);
    try {
      const res = await redownload(record.id);
      if (res.data.code === 0) {
        const tid = res.data.data.task_id;
        setCurrentTaskId(tid);
        message.success("重新下载任务已创建");
        startPolling(tid);
      } else {
        message.error(res.data.message);
        setDownloading(false);
      }
    } catch {
      message.error("重新下载请求失败");
      setDownloading(false);
    }
  };

  const startPolling = (tid) => {
    if (pollRef.current) clearInterval(pollRef.current);
    pollRef.current = setInterval(async () => {
      try {
        const res = await getProgress(tid);
        if (res.data.code === 0) {
          const p = res.data.data;
          setProgress(p);
          if (
            p.status === "done" ||
            p.status === "error" ||
            p.status === "cancelled"
          ) {
            clearInterval(pollRef.current);
            pollRef.current = null;
            setDownloading(false);
            if (p.status === "done") {
              message.success("下载完成！");
              fetchHistory();
            } else if (p.status === "error") {
              message.error(`下载失败: ${p.message}`);
            }
          }
        }
      } catch {
        clearInterval(pollRef.current);
        pollRef.current = null;
        setDownloading(false);
      }
    }, 1500);
  };

  const getProgressPercent = () => {
    if (!progress) return 0;
    if (progress.status === "done") return 100;
    if (progress.status === "merging") return progress.merge_progress || 90;
    return progress.video_progress || 0;
  };

  const columns = [
    {
      title: "封面",
      dataIndex: "cover",
      key: "cover",
      width: 100,
      render: (cover) => (
        <Image
          src={cover ? proxyImageUrl(cover) : ""}
          style={{ borderRadius: 4 }}
          width={80}
          height={50}
          fallback="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mN88P/BfwAJhAPk2iNxmAAAAABJRU5ErkJggg=="
        />
      ),
    },
    {
      title: "标题",
      dataIndex: "title",
      key: "title",
      ellipsis: true,
    },
    {
      title: "UP主",
      dataIndex: "uploader",
      key: "uploader",
      width: 120,
    },
    {
      title: "清晰度",
      dataIndex: "quality_desc",
      key: "quality_desc",
      width: 120,
      render: (desc) => <Tag color="blue">{desc || "-"}</Tag>,
    },
    {
      title: "文件大小",
      dataIndex: "file_size",
      key: "file_size",
      width: 100,
      render: (size) => formatSize(size),
    },
    {
      title: "下载时间",
      dataIndex: "download_time",
      key: "download_time",
      width: 180,
    },
    {
      title: "操作",
      key: "action",
      width: 120,
      render: (_, record) => (
        <Space>
          <Button
            type="link"
            icon={<RedoOutlined />}
            onClick={() => handleRedownload(record)}
            disabled={downloading}
          >
            重新下载
          </Button>
        </Space>
      ),
    },
  ];

  return (
    <div>
      <Title level={3}>
        <HistoryOutlined /> 下载历史
      </Title>

      <Table
        columns={columns}
        dataSource={records}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />

      <Modal
        title="下载进度"
        open={downloading || (progress && progress.status !== "done")}
        footer={null}
        closable={progress?.status === "error"}
        onCancel={() => setDownloading(false)}
      >
        <Progress
          percent={getProgressPercent()}
          status={
            progress?.status === "error"
              ? "exception"
              : progress?.status === "done"
                ? "success"
                : "active"
          }
        />
        <div style={{ marginTop: 8, color: "#666" }}>
          {downloading && <Spin size="small" style={{ marginRight: 8 }} />}
          {progress?.message || "准备中..."}
        </div>
      </Modal>

      {progress?.status === "done" && currentTaskId && (
        <Modal
          title="下载完成"
          open={true}
          onOk={() => {
            setProgress(null);
            setCurrentTaskId(null);
          }}
          onCancel={() => {
            setProgress(null);
            setCurrentTaskId(null);
          }}
          footer={[
            <Button
              key="close"
              onClick={() => {
                setProgress(null);
                setCurrentTaskId(null);
              }}
            >
              关闭
            </Button>,
            <Button
              key="download"
              type="primary"
              icon={<DownloadOutlined />}
              href={getDownloadUrl(currentTaskId)}
            >
              保存到本地
            </Button>,
          ]}
        >
          <p>文件已下载完成，点击按钮保存到本地。</p>
          {progress?.file_size && (
            <p>文件大小: {formatSize(progress.file_size)}</p>
          )}
        </Modal>
      )}
    </div>
  );
}
