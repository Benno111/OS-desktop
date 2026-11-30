PKG_CONFIG ?= pkg-config
PACKAGES = gtk+-3.0 json-glib-1.0

.PHONY: all clean
all: os8-desktop

os8-desktop: desktop.c Makefile
	flags=$$($(PKG_CONFIG) --cflags --libs $(PACKAGES)) && \
		$(CC) $(CPPFLAGS) $(CFLAGS) -std=c11 -Wall -Wextra $(LDFLAGS) -o $@ desktop.c $$flags $(LDLIBS)

clean:
	rm -f os8-desktop
