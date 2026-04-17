import { useState, useEffect, useRef } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { chatService } from '../services/api';
import {
  Search,
  MessageCircle,
  LogOut,
  Home,
  User,
  ArrowRight,
  Loader2,
  RefreshCw,
  UserCircle,
  Image,
  Mic,
  Video
} from 'lucide-react';
import './ChatList.css';

export default function ChatList() {
  const { user, profile, logout, isAuthenticated, loadProfile } = useAuth();
  const navigate = useNavigate();
  const [chats, setChats] = useState([]);
  const [loading, setLoading] = useState(true);
  const [searchQuery, setSearchQuery] = useState('');
  const [searchResult, setSearchResult] = useState(null);
  const [searching, setSearching] = useState(false);
  const [error, setError] = useState(null);
  const [userProfiles, setUserProfiles] = useState({});
  const pollingRef = useRef(null);
  const wsRef = useRef(null);

  useEffect(() => {
    if (!isAuthenticated) {
      navigate('/login');
    } else {
      loadProfile();
      fetchChats();
      
      const connectNotificationsWebSocket = () => {
        if (!user?.number || !user?.token) return;
        
        const wsUrl = `ws://localhost:8000/ws/notifications/?number=${user.number}&token=${user.token}`;
        wsRef.current = new WebSocket(wsUrl);
        
        wsRef.current.onopen = () => {
          console.log('✅ Notifications WebSocket connected');
        };
        
        wsRef.current.onmessage = (event) => {
          try {
            const data = JSON.parse(event.data);
            console.log('🔔 Notification received:', data);
            
            if (data.type === 'new_message') {
              fetchChats(false);
            }
          } catch (e) {
            console.error('Error parsing notification:', e);
          }
        };
        
        wsRef.current.onerror = (error) => {
          console.error('❌ Notifications WebSocket error:', error);
        };
        
        wsRef.current.onclose = () => {
          console.log('🔌 Notifications WebSocket disconnected');
          setTimeout(connectNotificationsWebSocket, 3000);
        };
      };
      
      connectNotificationsWebSocket();
    }

    return () => {
      if (pollingRef.current) {
        clearInterval(pollingRef.current);
      }
      if (wsRef.current) {
        wsRef.current.close();
      }
    };
  }, [isAuthenticated, navigate, user]);

  const fetchUserProfiles = async () => {
    try {
      const response = await chatService.getChats();
      if (response.success && response.chats) {
        const profiles = {};
        for (const chat of response.chats) {
          try {
            const profileRes = await chatService.getUserProfile(chat.other_user_number);
            if (profileRes.success) {
              profiles[chat.other_user_number] = profileRes.profile;
            }
          } catch (e) {
            console.error('Error fetching profile for', chat.other_user_number);
          }
        }
        setUserProfiles(profiles);
      }
    } catch (err) {
      console.error('Error fetching user profiles:', err);
    }
  };

  const fetchChats = async (showLoader = true) => {
    try {
      if (showLoader) setLoading(true);
      setError(null);
      const response = await chatService.getChats();
      if (response.success) {
        const newChats = response.chats || [];
        setChats(prevChats => {
          if (JSON.stringify(prevChats) !== JSON.stringify(newChats)) {
            fetchUserProfiles();
            return newChats;
          }
          return prevChats;
        });
      }
    } catch (err) {
      setError('فشل في تحميل المحادثات');
      console.error(err);
    } finally {
      if (showLoader) setLoading(false);
    }
  };

  const handleSearch = async (e) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;

    try {
      setSearching(true);
      setSearchResult(null);
      const response = await chatService.searchUsers(searchQuery);
      if (response.success && response.users && response.users.length > 0) {
        const foundUser = response.users[0];
        try {
          const profileRes = await chatService.getUserProfile(foundUser.number);
          if (profileRes.success) {
            foundUser.profile = profileRes.profile;
          }
        } catch (e) {}
        setSearchResult(foundUser);
      } else {
        setSearchResult({ notFound: true });
      }
    } catch (err) {
      console.error(err);
    } finally {
      setSearching(false);
    }
  };

  const startChat = async (userNumber) => {
    try {
      const response = await chatService.createOrGetChat(userNumber);
      if (response.success) {
        setSearchResult(null);
        setSearchQuery('');
        navigate(`/chat/${response.chat.id}`);
      }
    } catch (err) {
      console.error(err);
    }
  };

  const handleLogout = () => {
    logout();
    navigate('/');
  };

  const formatTime = (timestamp) => {
    if (!timestamp) return '';
    const date = new Date(timestamp);
    const now = new Date();
    const diff = now - date;
    const days = Math.floor(diff / (1000 * 60 * 60 * 24));
    
    if (days === 0) {
      return date.toLocaleTimeString('ar-EG', { hour: '2-digit', minute: '2-digit' });
    } else if (days === 1) {
      return 'أمس';
    } else if (days < 7) {
      return date.toLocaleDateString('ar-EG', { weekday: 'short' });
    } else {
      return date.toLocaleDateString('ar-EG', { day: 'numeric', month: 'short' });
    }
  };

  if (!isAuthenticated) {
    return null;
  }

  const getUserAvatar = (userNumber) => {
    const userProfile = userProfiles[userNumber];
    if (userProfile?.avatar) {
      return <img src={userProfile.avatar} alt="Avatar" className="avatar-img" />;
    }
    return null;
  };

  return (
    <div className="chatlist-page">
      <div className="chatlist-background"></div>

      <div className="chatlist-container">
        <header className="chatlist-header glass">
          <div className="header-user" onClick={() => navigate('/profile')}>
            {profile?.avatar ? (
              <img src={profile.avatar} alt="Avatar" className="header-avatar" />
            ) : (
              <div className="user-avatar">
                <User size={24} />
              </div>
            )}
            <div className="user-info">
              <h2>{profile?.name || user?.name}</h2>
              <span>@{user?.number}</span>
            </div>
          </div>
          <div className="header-actions">
            <button onClick={() => navigate('/profile')} className="icon-btn" title="الملف الشخصي">
              <UserCircle size={20} />
            </button>
            <button onClick={fetchChats} className="icon-btn" title="تحديث">
              <RefreshCw size={20} />
            </button>
            <Link to="/" className="icon-btn" title="الرئيسية">
              <Home size={20} />
            </Link>
            <button onClick={handleLogout} className="icon-btn logout" title="تسجيل الخروج">
              <LogOut size={20} />
            </button>
          </div>
        </header>

        <div className="search-section glass">
          <form onSubmit={handleSearch} className="search-form">
            <div className="search-input-wrapper">
              <Search className="search-icon" size={20} />
              <input
                type="text"
                value={searchQuery}
                onChange={(e) => setSearchQuery(e.target.value)}
                placeholder="ابحث برقم الصديق..."
                className="search-input"
              />
            </div>
            <button type="submit" className="btn btn-primary" disabled={searching}>
              {searching ? <Loader2 className="spin" size={20} /> : 'بحث'}
            </button>
          </form>

          {searchResult && (
            <div className="search-result glass animate-slideIn">
              {searchResult.notFound ? (
                <p className="no-result">لم يتم العثور على مستخدم</p>
              ) : (
                <div className="result-user">
                  <div className="result-avatar">
                    {searchResult.profile?.avatar ? (
                      <img src={searchResult.profile.avatar} alt="Avatar" className="avatar-img" />
                    ) : (
                      <User size={24} />
                    )}
                  </div>
                  <div className="result-info">
                    <h4>{searchResult.profile?.name || searchResult.name || 'مستخدم'}</h4>
                    <span>@{searchResult.number}</span>
                    {searchResult.profile?.bio && (
                      <p className="result-bio">{searchResult.profile.bio}</p>
                    )}
                  </div>
                  <button
                    onClick={() => startChat(searchResult.number)}
                    className="btn btn-primary btn-sm"
                  >
                    <MessageCircle size={18} />
                    محادثة
                  </button>
                </div>
              )}
            </div>
          )}
        </div>

        <div className="chats-section">
          <h3 className="section-title">
            <MessageCircle size={24} />
            محادثاتك
          </h3>

          {loading ? (
            <div className="loading-state">
              <Loader2 className="spin" size={40} />
              <p>جاري التحميل...</p>
            </div>
          ) : error ? (
            <div className="error-state glass">
              <p>{error}</p>
              <button onClick={fetchChats} className="btn btn-secondary">
                إعادة المحاولة
              </button>
            </div>
          ) : chats.length === 0 ? (
            <div className="empty-state glass">
              <div className="empty-icon">
                <MessageCircle size={64} />
              </div>
              <h4>لا توجد محادثات</h4>
              <p>ابحث عن صديق وابدأ محادثة جديدة</p>
            </div>
          ) : (
            <div className="chats-list">
              {chats.map((chat) => {
                const userProfile = userProfiles[chat.other_user_number];
                const hasUnread = chat.unread_count > 0;
                return (
                  <Link
                    key={chat.id}
                    to={`/chat/${chat.id}`}
                    className={`chat-item glass ${hasUnread ? 'has-unread' : ''}`}
                    onClick={() => {
                      setChats(prev => prev.map(c => 
                        c.id === chat.id ? {...c, unread_count: 0} : c
                      ));
                    }}
                  >
                    <div className="chat-avatar" onClick={(e) => {
                      e.preventDefault();
                      e.stopPropagation();
                      navigate(`/user/${chat.other_user_number}`);
                    }}>
                      {userProfile?.avatar ? (
                        <img src={userProfile.avatar} alt="Avatar" className="avatar-img" />
                      ) : (
                        <User size={24} />
                      )}
                      {userProfile?.is_online && <div className="online-dot"></div>}
                    </div>
                    <div className="chat-info">
                      <div className="chat-info-header">
                        <h4>{chat.other_user_name || 'مستخدم'}</h4>
                        {chat.last_message && (
                          <span className="chat-time">{formatTime(chat.last_message.timestamp)}</span>
                        )}
                      </div>
                      <div className="chat-info-preview">
                        {chat.last_message ? (
                          <>
                            {chat.last_message.image && <Image size={14} />}
                            {chat.last_message.audio && <Mic size={14} />}
                            {chat.last_message.video && <Video size={14} />}
                            <span>{chat.last_message.content || (chat.last_message.image ? 'صورة' : chat.last_message.audio ? 'صوت' : chat.last_message.video ? 'فيديو' : '')}</span>
                          </>
                        ) : (
                          <span className="no-messages">لا توجد رسائل بعد</span>
                        )}
                      </div>
                    </div>
                    {hasUnread && (
                      <div className="unread-badge">{chat.unread_count}</div>
                    )}
                    <ArrowRight className="chat-arrow" size={20} />
                  </Link>
                );
              })}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
