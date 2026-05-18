import React, { useEffect, useState } from "react";
import { Table, Button, message, Tag, Space } from "antd";
import { DownloadOutlined, LinkOutlined } from "@ant-design/icons";
import api from "../api";

export default function History() {
  const [data, setData] = useState([]);
  const [loading, setLoading] = useState(false);

  const fetchData = async () => {
    setLoading(true);
    try {
      const res = await api.get("/history");
      if (res.data.success) setData(res.data.data);
    } catch (e) {
      message.error("加载历史失败");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchData();
  }, []);

  const formatSize = (bytes) => {
    if (!bytes) return "-";
    if (bytes < 1024) return `${bytes} B`;
    if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(2)} KB`;
    if (bytes < 1024 * 1024 * 1024)
      return `${(bytes / 1024 / 1024).toFixed(2)} MB`;
    return `${(bytes / 1024 / 1024 / 1024).toFixed(2)} GB`;
  };

  const handleRedownload = async (record) => {
    try {
      const res = await api.post(
        `/redownload/${record.id}`,
        {},
        { responseType: "blob" },
      );
      const blob = new Blob([res.data]);
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `${record.title}_${record.quality}.mp4`;
      a.click();
      window.URL.revokeObjectURL(url);
      message.success("开始下载");
    } catch (e) {
      message.error("下载失败，可能原文件已丢失");
    }
  };

  const columns = [
    { title: "ID", dataIndex: "id", width: 80 },
    { title: "视频标题", dataIndex: "title", ellipsis: true },
    {
      title: "链接",
      dataIndex: "url",
      width: 80,
      render: (url) => (
        <a href={url} target="_blank" rel="noopener noreferrer">
          <LinkOutlined />
        </a>
      ),
    },
    {
      title: "清晰度",
      dataIndex: "quality",
      width: 120,
      render: (q) => <Tag color="blue">{q}</Tag>,
    },
    {
      title: "文件大小",
      dataIndex: "file_size",
      width: 120,
      render: (s) => formatSize(s),
    },
    { title: "下载时间", dataIndex: "created_at", width: 180 },
    {
      title: "操作",
      key: "action",
      width: 120,
      render: (_, record) => (
        <Button
          type="primary"
          size="small"
          icon={<DownloadOutlined />}
          onClick={() => handleRedownload(record)}
        >
          重新下载
        </Button>
      ),
    },
  ];

  return (
    <div>
      <h2>下载历史</h2>
      <Table
        columns={columns}
        dataSource={data}
        rowKey="id"
        loading={loading}
        pagination={{ pageSize: 10 }}
      />
    </div>
  );
}
