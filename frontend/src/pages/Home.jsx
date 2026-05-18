import React, { useState } from "react";
import {
  Input,
  Button,
  Card,
  Select,
  Progress,
  message,
  Descriptions,
  Image,
  Space,
  Tag,
} from "antd";
import { DownloadOutlined, SearchOutlined } from "@ant-design/icons";
import api from "../api";

export default function Home() {
  const [url, setUrl] = useState("");
  const [parsing, setParsing] = useState(false);
  const [videoInfo, setVideoInfo] = useState(null);
  const [selectedQuality, setSelectedQuality] = useState(null);
  const [downloading, setDownloading] = useState(false);
  const [progress, setProgress] = useState(0);
  const [progressMsg, setProgressMsg] = useState("");
  const [taskId, setTaskId] = useState(null);

  const handleParse = async () => {
    if (!url.trim()) {
      message.warning("请输入视频链接");
      return;
    }
    setParsing(true);
    try {
      const res = await api.post("/parse", { url });
      if (res.data.success) {
        setVideoInfo(res.data.data);
        setSelectedQuality(res.data.data.qualities[0]?.quality);
        message.success("解析成功");
      } else {
        message.error(res.data.error || "解析失败");
      }
    } catch (e) {
      message.error("解析失败");
    } finally {
      setParsing(false);
    }
  };

  const formatDuration = (s) => {
    if (!s) return "0:00";
    const m = Math.floor(s / 60);
    const sec = s % 60;
    return `${m}:${sec.toString().padStart(2, "0")}`;
  };

  const pollProgress = (tid) => {
    const timer = setInterval(async () => {
      try {
        const res = await api.get(`/progress/${tid}`);
        if (res.data.success) {
          setProgress(res.data.progress);
          setProgressMsg(res.data.message);
          if (res.data.status === "done") {
            clearInterval(timer);
            const dlRes = await api.get(`/download/file/${tid}`, {
              responseType: "blob",
            });
            const blob = new Blob([dlRes.data]);
            const dlUrl = window.URL.createObjectURL(blob);
            const a = document.createElement("a");
            a.href = dlUrl;
            a.download = `${videoInfo.title}_${selectedQuality}.mp4`;
            a.click();
            window.URL.revokeObjectURL(dlUrl);
            message.success("下载完成");
            setDownloading(false);
            setTaskId(null);
          } else if (res.data.status === "error") {
            clearInterval(timer);
            message.error(res.data.error || "下载失败");
            setDownloading(false);
            setTaskId(null);
          }
        }
      } catch (e) {
        clearInterval(timer);
        setDownloading(false);
      }
    }, 1000);
  };

  const handleDownload = async () => {
    if (!videoInfo || !selectedQuality) return;
    setDownloading(true);
    setProgress(0);
    setProgressMsg("准备下载...");
    try {
      const res = await api.post("/download", {
        bvid: videoInfo.bvid,
        cid: videoInfo.cid,
        quality: selectedQuality,
        title: videoInfo.title,
      });
      if (res.data.success) {
        setTaskId(res.data.task_id);
        pollProgress(res.data.task_id);
      } else {
        message.error(res.data.error || "下载失败");
        setDownloading(false);
      }
    } catch (e) {
      message.error("下载失败");
      setDownloading(false);
    }
  };

  const getCoverUrl = (cover) => {
    if (!cover) return "";
    const proxied = `/api/proxy-image?url=${encodeURIComponent(cover)}`;
    return proxied;
  };

  return (
    <Space direction="vertical" size="large" style={{ width: "100%" }}>
      <Card title="视频解析">
        <Space style={{ width: "100%" }}>
          <Input
            placeholder="请输入B站视频链接，如 https://www.bilibili.com/video/BVxxxxxx"
            value={url}
            onChange={(e) => setUrl(e.target.value)}
            onPressEnter={handleParse}
            style={{ flex: 1 }}
            size="large"
          />
          <Button
            type="primary"
            icon={<SearchOutlined />}
            onClick={handleParse}
            loading={parsing}
            size="large"
          >
            解析
          </Button>
        </Space>
      </Card>

      {videoInfo && (
        <Card title={videoInfo.title}>
          <div style={{ display: "flex", gap: 24 }}>
            <Image
              src={getCoverUrl(videoInfo.cover)}
              width={200}
              fallback="data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='200' height='125'%3E%3Crect width='200' height='125' fill='%23eee'/%3E%3Ctext x='50%25' y='50%25' dominant-baseline='middle' text-anchor='middle' fill='%23999' font-size='14'%3E封面%3C/text%3E%3C/svg%3E"
            />
            <Descriptions column={1} bordered size="small">
              <Descriptions.Item label="UP主">
                {videoInfo.owner}
              </Descriptions.Item>
              <Descriptions.Item label="时长">
                {formatDuration(videoInfo.duration)}
              </Descriptions.Item>
              <Descriptions.Item label="BV号">
                {videoInfo.bvid}
              </Descriptions.Item>
              <Descriptions.Item label="清晰度">
                <Select
                  value={selectedQuality}
                  onChange={setSelectedQuality}
                  style={{ width: 200 }}
                  options={videoInfo.qualities.map((q) => ({
                    value: q.quality,
                    label: q.label,
                  }))}
                />
              </Descriptions.Item>
            </Descriptions>
          </div>

          {downloading && (
            <div style={{ marginTop: 24 }}>
              <Progress
                percent={progress}
                status={progress >= 100 ? "success" : "active"}
              />
              <div style={{ marginTop: 8, color: "#666" }}>{progressMsg}</div>
            </div>
          )}

          <div style={{ marginTop: 24 }}>
            <Button
              type="primary"
              icon={<DownloadOutlined />}
              size="large"
              onClick={handleDownload}
              loading={downloading}
              disabled={downloading}
            >
              {downloading ? "下载中..." : "开始下载"}
            </Button>
          </div>
        </Card>
      )}
    </Space>
  );
}
