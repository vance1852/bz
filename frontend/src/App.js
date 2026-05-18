import React, { useState, useEffect } from "react";
import {
  Routes,
  Route,
  Navigate,
  useNavigate,
  useLocation,
} from "react-router-dom";
import { Layout, Menu, Button, message } from "antd";
import {
  VideoCameraOutlined,
  HistoryOutlined,
  LogoutOutlined,
  LoginOutlined,
} from "@ant-design/icons";
import { checkLogin, logout } from "./utils/api";
import LoginPage from "./pages/LoginPage";
import MainPage from "./pages/MainPage";
import HistoryPage from "./pages/HistoryPage";

const { Sider, Content, Header } = Layout;

function App() {
  const [loggedIn, setLoggedIn] = useState(false);
  const [username, setUsername] = useState("");
  const [loading, setLoading] = useState(true);
  const navigate = useNavigate();
  const location = useLocation();

  useEffect(() => {
    checkLogin()
      .then((res) => {
        if (res.data.code === 0) {
          setLoggedIn(true);
          setUsername(res.data.data.username);
        } else {
          setLoggedIn(false);
        }
      })
      .catch(() => setLoggedIn(false))
      .finally(() => setLoading(false));
  }, []);

  const handleLogout = async () => {
    try {
      await logout();
      setLoggedIn(false);
      setUsername("");
      message.success("已退出登录");
      navigate("/login");
    } catch {
      message.error("退出失败");
    }
  };

  if (loading) return null;

  if (!loggedIn && location.pathname !== "/login") {
    return <Navigate to="/login" replace />;
  }

  if (loggedIn && location.pathname === "/login") {
    return <Navigate to="/" replace />;
  }

  if (!loggedIn) {
    return (
      <Routes>
        <Route
          path="/login"
          element={
            <LoginPage
              onLogin={(u) => {
                setLoggedIn(true);
                setUsername(u);
                navigate("/");
              }}
            />
          }
        />
      </Routes>
    );
  }

  const menuItems = [
    { key: "/", icon: <VideoCameraOutlined />, label: "视频下载" },
    { key: "/history", icon: <HistoryOutlined />, label: "下载历史" },
  ];

  const selectedKey = location.pathname === "/history" ? "/history" : "/";

  return (
    <Layout style={{ minHeight: "100vh" }}>
      <Sider theme="dark" width={200}>
        <div
          style={{
            height: 64,
            display: "flex",
            alignItems: "center",
            justifyContent: "center",
            color: "#fff",
            fontSize: 18,
            fontWeight: "bold",
          }}
        >
          B站下载工具
        </div>
        <Menu
          theme="dark"
          mode="inline"
          selectedKeys={[selectedKey]}
          items={menuItems}
          onClick={({ key }) => navigate(key)}
        />
      </Sider>
      <Layout>
        <Header
          style={{
            background: "#fff",
            padding: "0 24px",
            display: "flex",
            justifyContent: "flex-end",
            alignItems: "center",
            boxShadow: "0 1px 4px rgba(0,0,0,0.1)",
          }}
        >
          <span style={{ marginRight: 16 }}>欢迎, {username}</span>
          <Button icon={<LogoutOutlined />} onClick={handleLogout}>
            退出
          </Button>
        </Header>
        <Content
          style={{
            margin: 24,
            padding: 24,
            background: "#fff",
            borderRadius: 8,
            minHeight: 360,
          }}
        >
          <Routes>
            <Route path="/" element={<MainPage />} />
            <Route path="/history" element={<HistoryPage />} />
          </Routes>
        </Content>
      </Layout>
    </Layout>
  );
}

export default App;
