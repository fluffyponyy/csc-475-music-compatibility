import sqlite3
con = sqlite3.connect('lastfm-tags.db')
con.executescript("""
    CREATE INDEX IF NOT EXISTS idx_track ON TRACK (Name, AlbumName, ArtistName);
    CREATE INDEX IF NOT EXISTS idx_album ON ALBUM (Name, ArtistName);
    CREATE INDEX IF NOT EXISTS idx_artist ON ARTIST (Name);
    CREATE INDEX IF NOT EXISTS idx_pop ON ARTIST_POP (Name);
    """)
con.commit()
con.close()