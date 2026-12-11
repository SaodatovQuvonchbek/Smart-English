package config

import (
	"bufio"
	"os"
	"path/filepath"
	"strings"
)

// Config — .env + muhit o'zgaruvchilaridan o'qiladi (0 tashqi kutubxona).
type Config struct {
	Port       string
	DBEngine   string // sqlite | postgres
	DBPath     string // sqlite fayl yo'li
	DSN        string // postgres DSN
	JWTSecret  string
	DataDir    string
	AdminUser  string
	AdminPass  string
}

func Load(dataDir string) *Config {
	loadDotEnv(filepath.Join(dataDir, ".env"))
	c := &Config{
		Port:      getenv("PORT", "80"),
		DBEngine:  strings.ToLower(getenv("DB_ENGINE", "sqlite")),
		DBPath:    getenv("SQLITE_PATH", filepath.Join(dataDir, "smartenglish.db")),
		DSN:       getenv("DATABASE_URL", ""),
		JWTSecret: getenv("JWT_SECRET", ""),
		DataDir:   dataDir,
		AdminUser: getenv("INITIAL_ADMIN_USERNAME", ""),
		AdminPass: getenv("INITIAL_ADMIN_PASSWORD", ""),
	}
	if c.DSN == "" && c.DBEngine == "postgres" {
		host := getenv("DB_HOST", "127.0.0.1")
		port := getenv("DB_PORT", "5432")
		name := getenv("DB_NAME", "smartenglish")
		user := getenv("DB_USER", "smartenglish")
		pass := getenv("DB_PASSWORD", "")
		c.DSN = "postgres://" + user + ":" + pass + "@" + host + ":" + port + "/" + name
	}
	return c
}

func getenv(key, def string) string {
	if v := strings.TrimSpace(os.Getenv(key)); v != "" {
		return v
	}
	return def
}

func loadDotEnv(path string) {
	f, err := os.Open(path)
	if err != nil {
		return
	}
	defer f.Close()
	sc := bufio.NewScanner(f)
	for sc.Scan() {
		line := strings.TrimSpace(sc.Text())
		if line == "" || strings.HasPrefix(line, "#") || !strings.Contains(line, "=") {
			continue
		}
		k, v, _ := strings.Cut(line, "=")
		k = strings.TrimSpace(k)
		v = strings.Trim(strings.TrimSpace(v), `"'`)
		if os.Getenv(k) == "" {
			os.Setenv(k, v)
		}
	}
}
