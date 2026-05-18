import React, { useState, useRef, useEffect } from "react";
import {
  Input,
  Button,
  Card,
  Descriptions,
  Select,
  Image,
  Progress,
  message,
  Space,
  Spin,
  Typography,
} from "antd";
import {
  SearchOutlined,
  DownloadOutlined,
  LinkOutlined,
} from "@ant-design/icons";
import {
  parseVideo,
  downloadVideo,
  getProgress,
  getDownloadUrl,
  proxyImageUrl,
} from "../utils/api";

const { Title } = Typography;

export default function MainPage() {
  const [url, setUrl] = useState("");
  const [parsing, setParsing] = useState(false);
  const [videoInfo, setVideoInfo] = useState(null);
  const [qualities, setQualities] = useState([]);
  const [selectedQn, setSelectedQn] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [progress, setProgress] = useState(null);
  const [taskId, setTaskId] = useState(null);
  const pollRef = useRef(null);

  useEffect(() => {
    return () => {
      if (pollRef.current) clearInterval(pollRef.current);
    };
  }, []);

  const handleParse = async () => {
    if (!url.trim()) {
      message.warning("请输入视频链接");
      return;
    }
    setParsing(true);
    setVideoInfo(null);
    setQualities([]);
    setSelectedQn(null);
    try {
      const res = await parseVideo(url);
      if (res.data.code === 0) {
        setVideoInfo(res.data.data.info);
        setQualities(res.data.data.qualities);
        if (res.data.data.qualities.length > 0) {
          setSelectedQn(res.data.data.qualities[0].qn);
        }
        message.success("解析成功");
      } else {
        message.error(res.data.message);
      }
    } catch {
      message.error("解析请求失败");
    } finally {
      setParsing(false);
    }
  };

  const handleDownload = async () => {
    if (!videoInfo || !selectedQn) {
      message.warning("请先解析视频并选择清晰度");
      return;
    }
    setDownloading(true);
    setProgress(null);
    try {
      const res = await downloadVideo(
        videoInfo.bvid,
        videoInfo.cid,
        selectedQn,
      );
      if (res.data.code === 0) {
        const tid = res.data.data.task_id;
        setTaskId(tid);
        message.success("下载任务已创建");
        startPolling(tid);
      } else {
        message.error(res.data.message);
        setDownloading(false);
      }
    } catch {
      message.error("下载请求失败");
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

  const formatDuration = (sec) => {
    const m = Math.floor(sec / 60);
    const s = sec % 60;
    return `${m}:${s.toString().padStart(2, "0")}`;
  };

  const formatSize = (bytes) => {
    if (!bytes) return "-";
    if (bytes < 1024) return bytes + " B";
    if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + " KB";
    if (bytes < 1024 * 1024 * 1024)
      return (bytes / (1024 * 1024)).toFixed(1) + " MB";
    return (bytes / (1024 * 1024 * 1024)).toFixed(2) + " GB";
  };

  const getProgressPercent = () => {
    if (!progress) return 0;
    if (progress.status === "done") return 100;
    if (progress.status === "merging") return progress.merge_progress || 90;
    return progress.video_progress || 0;
  };

  return (
    <div>
      <Title level={3}>
        <LinkOutlined /> 视频下载
      </Title>

      <Card style={{ marginBottom: 24 }}>
        <Space.Compact style={{ width: "100%" }}>
          <Input
            size="large"
            placeholder="输入B站视频链接，如 https://www.bilibili.com/video/BVxxxxxx"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onPressEnter={handleParse}
            prefix={<LinkOutlined />}
          />
          <Button
            type="primary"
            size="large"
            icon={<SearchOutlined />}
            onClick={handleParse}
            loading={parsing}
          >
            解析
          </Button>
        </Space.Compact>
      </Card>

      {videoInfo && (
        <Card style={{ marginBottom: 24 }}>
          <div style={{ display: "flex", gap: 24, flexWrap: "wrap" }}>
            <div>
              <Image
                src={proxyImageUrl(videoInfo.cover)}
                alt={videoInfo.title}
                style={{ borderRadius: 8, maxHeight: 200 }}
                fallback="data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mN88P/BfwAJhAPk2iNxmAAAAABJRU5ErkJggg=="
              />
            </div>
            <div style={{ flex: 1, minWidth: 250 }}>
              <Descriptions column={1} size="small">
                <Descriptions.Item label="标题">
                  <strong style={{ fontSize: 16 }}>{videoInfo.title}</strong>
                </Descriptions.Item>
                <Descriptions.Item label="UP主">
                  {videoInfo.uploader}
                </Descriptions.Item>
                <Descriptions.Item label="时长">
                  {formatDuration(videoInfo.duration)}
                </Descriptions.Item>
                <Descriptions.Item label="BV号">
                  {videoInfo.bvid}
                </Descriptions.Item>
              </Descriptions>
            </div>
          </div>
        </Card>
      )}

      {videoInfo && qualities.length > 0 && (
        <Card style={{ marginBottom: 24 }}>
          <div
            style={{
              display: "flex",
              alignItems: "center",
              gap: 16,
              flexWrap: "wrap",
            }}
          >
            <span>选择清晰度：</span>
            <Select
              value={selectedQn}
              onChange={setSelectedQn}
              style={{ minWidth: 200 }}
              options={qualities.map((q) => ({ value: q.qn, label: q.desc }))}
            />
            <Button
              type="primary"
              icon={<DownloadOutlined />}
              onClick={handleDownload}
              loading={downloading}
              size="large"
            >
              下载视频
            </Button>
          </div>
        </Card>
      )}

      {(downloading || progress) && (
        <Card>
          <Title level={5}>下载进度</Title>
          <Progress
            percent={getProgressPercent()}
            status={
              progress?.status === "error"
                ? "exception"
                : progress?.status === "done"
                  ? "success"
                  : "active"
            }
            style={{ marginBottom: 16 }}
          />
          <div style={{ color: "#666" }}>
            {downloading && <Spin size="small" style={{ marginRight: 8 }} />}
            {progress?.message || "准备中..."}
            {progress?.status === "done" && progress?.file_size && (
              <span> | 文件大小: {formatSize(progress.file_size)}</span>
            )}
          </div>
          {progress?.status === "done" && taskId && (
            <Button
              type="primary"
              icon={<DownloadOutlined />}
              href={getDownloadUrl(taskId)}
              style={{ marginTop: 16 }}
            >
              保存到本地
            </Button>
          )}
        </Card>
      )}
    </div>
  );
}
