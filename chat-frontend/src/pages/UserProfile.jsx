import { useState, useEffect } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { chatService } from '../services/api';
import {
  ArrowRight,
  MessageCircle,
  User,
  Loader2,
  Calendar,
  Clock
} from 'lucide-react';
import './UserProfile.css';

export default function UserProfile() {
  const { userNumber } = useParams();
  const { user } = useAuth();
  const navigate = useNavigate();
  const [profile, setProfile] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  useEffect(() => {
    fetchProfile();
  }, [userNumber]);

  const fetchProfile = async () => {
    try {
      setLoading(true);
      const response = await chatService.getUserProfile(userNumber);
      if (response.success) {
        setProfile(response.profile);
      } else {
        setError(response.message || 'فشل في تحميل الملف الشخصي');
      }
    } catch (err) {
      setError('حدث خطأ في الاتصال');
    } finally {
      setLoading(false);
    }
  };

  const startChat = async () => {
    try {
      const response = await chatService.createOrGetChat(userNumber);
      if (response.success) {
        navigate(`/chat/${response.chat.id}`);
      }
    } catch (err) {
      console.error('Error starting chat:', err);
    }
  };

  const formatDate = (isoString) => {
    if (!isoString) return 'غير معروف';
    const date = new Date(isoString);
    return date.toLocaleDateString('ar-EG', {
      year: 'numeric',
      month: 'long',
      day: 'numeric'
    });
  };

  if (loading) {
    return (
      <div className="user-profile-page">
        <div className="profile-loading">
          <Loader2 className="spin" size={40} />
          <p>جاري التحميل...</p>
        </div>
      </div>
    );
  }

  if (error) {
    return (
      <div className="user-profile-page">
        <header className="profile-header glass">
          <button className="back-btn" onClick={() => navigate(-1)}>
            <ArrowRight size={24} />
          </button>
          <h1>خطأ</h1>
        </header>
        <div className="error-state">
          <p>{error}</p>
          <button onClick={() => navigate(-1)} className="btn btn-secondary">
            <ArrowRight size={18} />
            رجوع
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="user-profile-page">
      <div className="profile-background"></div>
      
      <header className="profile-header glass">
        <button className="back-btn" onClick={() => navigate(-1)}>
          <ArrowRight size={24} />
        </button>
        <h1>الملف الشخصي</h1>
      </header>

      <div className="profile-container">
        <div className="profile-card glass">
          <div className="profile-avatar">
            {profile?.avatar ? (
              <img src={profile.avatar} alt="Avatar" className="avatar-image" />
            ) : (
              <div className="avatar-placeholder">
                {profile?.name?.charAt(0) || profile?.number?.charAt(0) || '?'}
              </div>
            )}
            {profile?.is_online && <div className="online-badge">متصل</div>}
          </div>

          <h2 className="profile-name">{profile?.name || 'مستخدم'}</h2>
          <span className="profile-number">@{profile?.number}</span>

          {profile?.bio && (
            <p className="profile-bio">{profile.bio}</p>
          )}

          <div className="profile-stats">
            {profile?.last_seen && (
              <div className="stat-item">
                <Clock size={18} />
                <span>آخر ظهور: {formatDate(profile.last_seen)}</span>
              </div>
            )}
          </div>

          <button 
            className="btn btn-primary message-btn"
            onClick={startChat}
          >
            <MessageCircle size={20} />
            إرسال رسالة
          </button>
        </div>
      </div>
    </div>
  );
}
