import { Link } from 'react-router-dom';
import { useAuth } from '../contexts/AuthContext';
import { MessageCircle, LogIn, UserPlus, Users } from 'lucide-react';
import './Home.css';

export default function Home() {
  const { isAuthenticated, user } = useAuth();

  return (
    <div className="home-page">
      <div className="home-background">
        <div className="grid-overlay"></div>
        <div className="glow glow-1"></div>
        <div className="glow glow-2"></div>
      </div>

      <div className="home-content animate-fadeIn">
        <div className="hero-section">
          <div className="hero-icon">
            <MessageCircle size={64} />
          </div>
          <h1 className="hero-title">
            <span className="text-gradient">نظام المراسلة</span>
            <br />
            الآمن والسريع
          </h1>
          <p className="hero-subtitle">
            تواصل مع أصدقائك بسهولة وأمان عبر منصتنا المتقدمة
          </p>
        </div>

        <div className="action-cards">
          {isAuthenticated ? (
            <Link to="/chats" className="action-card glass">
              <div className="card-icon">
                <Users size={32} />
              </div>
              <h3>محادثاتي</h3>
              <p>مرحباً {user?.name}، تابع محادثاتك</p>
              <span className="card-arrow">→</span>
            </Link>
          ) : (
            <>
              <Link to="/login" className="action-card glass">
                <div className="card-icon">
                  <LogIn size={32} />
                </div>
                <h3>تسجيل الدخول</h3>
                <p>لديك حساب؟ ادخل الآن</p>
                <span className="card-arrow">→</span>
              </Link>

              <Link to="/register" className="action-card glass">
                <div className="card-icon">
                  <UserPlus size={32} />
                </div>
                <h3>إنشاء حساب</h3>
                <p>انضم إلينا اليوم</p>
                <span className="card-arrow">→</span>
              </Link>
            </>
          )}
        </div>

        <div className="features">
          <div className="feature glass">
            <div className="feature-icon">🔒</div>
            <h4>أمان عالي</h4>
            <p>تشفير كامل للرسائل</p>
          </div>
          <div className="feature glass">
            <div className="feature-icon">⚡</div>
            <h4>سرعة فائقة</h4>
            <p>رسائل فورية</p>
          </div>
          <div className="feature glass">
            <div className="feature-icon">📎</div>
            <h4>وسائط متعددة</h4>
            <p>صور وفيديوهات</p>
          </div>
        </div>

        <div className="social-links">
          <a
            href="https://www.instagram.com/mohamed_1_mokhtar"
            target="_blank"
            rel="noopener noreferrer"
            className="social-link instagram"
          >
            <span style={{fontSize: '24px'}}>📸</span>
          </a>
          <a
            href="https://www.facebook.com/share/19qyanYSPa/"
            target="_blank"
            rel="noopener noreferrer"
            className="social-link facebook"
          >
            <span style={{fontSize: '24px'}}>📘</span>
          </a>
          <a
            href="https://github.com/mokhtar919/"
            target="_blank"
            rel="noopener noreferrer"
            className="social-link github"
          >
            <span style={{fontSize: '24px'}}>💻</span>
          </a>
        </div>
      </div>
    </div>
  );
}
