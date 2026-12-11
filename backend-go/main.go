package main

import (
	"embed"
	"fmt"
	"io/fs"
	"net/http"
	"os"
	"path/filepath"
	"strings"

	"github.com/gin-contrib/gzip"
	"github.com/gin-gonic/gin"

	"smartenglish/internal/auth"
	"smartenglish/internal/config"
	"smartenglish/internal/db"
	"smartenglish/internal/handlers"
	"smartenglish/internal/seed"
)

//go:embed frontend/dist
var frontendFS embed.FS

func main() {
	exe, _ := os.Executable()
	dataDir := filepath.Join(filepath.Dir(exe), "data")
	if _, err := os.Stat("backend-go"); err == nil {
		dataDir = filepath.Join("data") // dev rejimi (repo ildizi)
	}
	os.MkdirAll(dataDir, 0o755)

	cfg := config.Load(dataDir)
	if cfg.JWTSecret == "" {
		cfg.JWTSecret = "smart-english-dev-secret-change-me"
	}

	database, err := db.Open(cfg.DBEngine, cfg.DBPath, cfg.DSN)
	if err != nil {
		fmt.Println("Baza ochilmadi:", err)
		os.Exit(1)
	}
	if err := seed.Run(database); err != nil {
		fmt.Println("Seed xatoligi:", err)
		os.Exit(1)
	}
	fmt.Println("Smart English (Go) tayyor. Port:", cfg.Port)

	gin.SetMode(gin.ReleaseMode)
	r := gin.New()
	r.Use(gin.Recovery(), gzip.Gzip(gzip.DefaultCompression))
	s := &handlers.Server{DB: database, Secret: cfg.JWTSecret}

	r.GET("/health", s.Health)
	api := r.Group("/api")
	api.POST("/auth/login", s.Login)
	api.POST("/auth/register", s.Register)
	protected := api.Group("", auth.Middleware(cfg.JWTSecret))
	protected.GET("/me", s.Me)
	protected.GET("/dashboard", s.Dashboard)
	api.GET("/tracks", s.Tracks) // ochiq katalog (registratsiya sahifasi uchun)
	protected.POST("/tracks", s.Tracks)
	protected.GET("/courses", s.Courses)
	protected.POST("/courses", s.Courses)
	protected.GET("/courses/:id", s.CourseByID)
	protected.GET("/modules", s.Modules)
	protected.GET("/lessons", s.Lessons)
	protected.POST("/lessons/:id/progress", s.LessonProgress)
	protected.GET("/question-bank", s.Questions)
	protected.POST("/question-bank", s.Questions)
	protected.GET("/assessments", s.Assessments)
	protected.POST("/assessments", s.Assessments)
	protected.POST("/assessments/:id/start", s.StartAttempt)
	protected.POST("/attempts/:id/save", s.SaveAnswer)
	protected.POST("/attempts/:id/submit", s.SubmitAttempt)
	protected.GET("/attempts", s.Attempts)
	protected.GET("/submissions", s.Submissions)
	protected.POST("/submissions", s.Submissions)
	protected.POST("/submissions/:id/grade", s.GradeSubmission)
	protected.GET("/users", s.Users)
	protected.POST("/users", s.Users)
	protected.POST("/users/:id/deactivate", s.DeactivateUser)
	protected.GET("/enrollments", s.Enrollments)
	protected.POST("/enrollments", s.Enrollments)
	protected.GET("/groups", s.Groups)
	protected.POST("/groups", s.Groups)
	protected.GET("/live-sessions", s.LiveSessions)
	protected.POST("/live-sessions", s.LiveSessions)
	protected.POST("/attendance/check-in", s.CheckIn)
	protected.GET("/vocabulary", s.Vocabulary)
	protected.POST("/vocabulary", s.Vocabulary)
	protected.POST("/vocabulary/:id/review", s.ReviewVocabulary)
	protected.GET("/recommendations", s.Recommendations)

	// Frontend (embed) + SPA fallback
	r.NoRoute(func(c *gin.Context) {
		p := strings.TrimPrefix(c.Request.URL.Path, "/")
		if p == "" {
			p = "index.html"
		}
		data, err := frontendFS.ReadFile("frontend/dist/" + p)
		if err != nil {
			data, _ = frontendFS.ReadFile("frontend/dist/index.html")
			c.Data(http.StatusOK, "text/html; charset=utf-8", data)
			return
		}
		// Hashlangan assetlar uzoq keshda, index.html har doim yangi
		if strings.HasPrefix(p, "assets/") {
			c.Header("Cache-Control", "public, max-age=31536000, immutable")
		} else {
			c.Header("Cache-Control", "no-cache")
		}
		c.Data(http.StatusOK, "text/html; charset=utf-8", data)
	})
	_ = fs.Sub // embed FS ishlatilganini belgilash

	if err := r.Run("0.0.0.0:" + cfg.Port); err != nil {
		fmt.Println("Server ishga tushmadi:", err)
		os.Exit(1)
	}
}
