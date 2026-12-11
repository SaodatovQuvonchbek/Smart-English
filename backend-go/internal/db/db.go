package db

import (
	"database/sql"
	_ "embed"
	"strconv"
	"strings"
	"time"

	_ "github.com/jackc/pgx/v5/stdlib"
	_ "modernc.org/sqlite"
)

//go:embed schema.sql
var schema string

// DB — SQLite (default) yoki Postgres. So'rovlar "?" placeholderda yoziladi.
type DB struct {
	*sql.DB
	Postgres bool
}

func Open(engine, path, dsn string) (*DB, error) {
	var raw *sql.DB
	var err error
	pg := engine == "postgres"
	if pg {
		raw, err = sql.Open("pgx", dsn)
	} else {
		raw, err = sql.Open("sqlite", path+"?_pragma=busy_timeout(5000)&_pragma=journal_mode(WAL)")
	}
	if err != nil {
		return nil, err
	}
	if err := raw.Ping(); err != nil {
		return nil, err
	}
	if pg {
		raw.SetMaxOpenConns(10)
		raw.SetConnMaxLifetime(5 * time.Minute)
	} else {
		raw.SetMaxOpenConns(1) // SQLite: bitta yozuvchi (WAL + busy_timeout bilan)
	}
	d := &DB{DB: raw, Postgres: pg}
	if err := d.Migrate(); err != nil {
		return nil, err
	}
	return d, nil
}

func (d *DB) Migrate() error {
	schemaSQL := schema
	if d.Postgres {
		schemaSQL = strings.ReplaceAll(schemaSQL, "INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
	}
	stmts := strings.Split(schemaSQL, ";")
	for _, s := range stmts {
		s = strings.TrimSpace(s)
		if s == "" {
			continue
		}
		if _, err := d.Exec(s); err != nil {
			return err
		}
	}
	return nil
}

// Q — placeholderlarni Postgres ($1,$2...) formatiga o'giradi.
func (d *DB) Q(query string) string {
	if !d.Postgres {
		return query
	}
	var b strings.Builder
	n := 0
	for _, r := range query {
		if r == '?' {
			n++
			b.WriteString("$")
			b.WriteString(strconv.Itoa(n))
		} else {
			b.WriteRune(r)
		}
	}
	return b.String()
}

// LastID — INSERT dan keyin id qaytaradi (SQLite va Postgres bir xil).
func (d *DB) LastID(res sql.Result) (int64, error) {
	return res.LastInsertId()
}
