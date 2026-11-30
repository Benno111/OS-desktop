/* OS8 desktop shell for X11. */
#include <gtk/gtk.h>
#include <json-glib/json-glib.h>
#include <stdio.h>

enum { PANEL_HEIGHT = 48 };

typedef struct {
    GtkWidget *window;
    GtkWidget *dock_window;
    GtkWidget *canvas;
    GtkWidget *clock;
    GtkWidget *start;
    GtkWidget *menu;
    GdkPixbuf *wallpaper;
    GFileInfo *wallpaper_info;
    gchar *wallpaper_path;
    gchar *default_wallpaper;
    gchar *config_path;
    gchar *app_script;
    gboolean session;
} Desktop;

static void show_error(GtkWidget *parent, GError *error)
{
    GtkWidget *dialog = gtk_message_dialog_new(
        GTK_WINDOW(gtk_widget_get_toplevel(parent)), GTK_DIALOG_DESTROY_WITH_PARENT,
        GTK_MESSAGE_ERROR, GTK_BUTTONS_CLOSE, "%s", error->message);
    gtk_window_set_title(GTK_WINDOW(dialog), "OS8");
    g_signal_connect_swapped(dialog, "response", G_CALLBACK(gtk_widget_destroy), dialog);
    gtk_widget_show(dialog);
    g_error_free(error);
}

static void launch_app(GtkMenuItem *item, gpointer data)
{
    Desktop *desktop = data;
    GAppInfo *app = g_object_get_data(G_OBJECT(item), "os8-app");
    GdkDisplay *display = gtk_widget_get_display(desktop->start);
    g_autoptr(GdkAppLaunchContext) context = gdk_display_get_app_launch_context(display);
    gdk_app_launch_context_set_timestamp(context, gtk_get_current_event_time());

    GError *error = NULL;
    if (!g_app_info_launch(app, NULL, G_APP_LAUNCH_CONTEXT(context), &error))
        show_error(desktop->start, error);
}

static void launch_command(GtkWidget *parent, gchar **argv)
{
    GError *error = NULL;
    if (!g_spawn_async(NULL, argv, NULL, G_SPAWN_SEARCH_PATH, NULL, NULL, NULL, &error))
        show_error(parent, error);
}

static void run_command(GtkMenuItem *item, gpointer data)
{
    (void)item;
    Desktop *desktop = data;
    GtkWidget *dialog = gtk_dialog_new_with_buttons(
        "Run Command", GTK_WINDOW(gtk_widget_get_toplevel(desktop->start)),
        GTK_DIALOG_MODAL | GTK_DIALOG_DESTROY_WITH_PARENT,
        "_Cancel", GTK_RESPONSE_CANCEL, "_Run", GTK_RESPONSE_ACCEPT, NULL);
    GtkWidget *entry = gtk_entry_new();
    GtkWidget *content = gtk_dialog_get_content_area(GTK_DIALOG(dialog));
    gtk_container_set_border_width(GTK_CONTAINER(content), 12);
    gtk_entry_set_placeholder_text(GTK_ENTRY(entry), "Program and arguments");
    gtk_entry_set_width_chars(GTK_ENTRY(entry), 42);
    gtk_entry_set_activates_default(GTK_ENTRY(entry), TRUE);
    gtk_container_add(GTK_CONTAINER(content), entry);
    gtk_dialog_set_default_response(GTK_DIALOG(dialog), GTK_RESPONSE_ACCEPT);
    gtk_widget_show_all(content);

    if (gtk_dialog_run(GTK_DIALOG(dialog)) == GTK_RESPONSE_ACCEPT) {
        g_autofree gchar *command = g_strdup(gtk_entry_get_text(GTK_ENTRY(entry)));
        g_auto(GStrv) argv = NULL;
        GError *error = NULL;
        if (*g_strstrip(command)) {
            if (g_shell_parse_argv(command, NULL, &argv, &error))
                launch_command(desktop->start, argv);
            else
                show_error(desktop->start, error);
        }
    }
    gtk_widget_destroy(dialog);
}

static gint app_order(gconstpointer first, gconstpointer second)
{
    GAppInfo *a = G_APP_INFO((gpointer)first);
    GAppInfo *b = G_APP_INFO((gpointer)second);
    gint order = g_utf8_collate(g_app_info_get_display_name(a), g_app_info_get_display_name(b));
    return order ? order : g_strcmp0(g_app_info_get_id(a), g_app_info_get_id(b));
}

static void refresh_start_menu(GtkWidget *menu, gpointer data)
{
    GList *children = gtk_container_get_children(GTK_CONTAINER(menu));
    for (GList *child = children; child; child = child->next)
        gtk_widget_destroy(child->data);
    g_list_free(children);

    GList *apps = g_list_sort(g_app_info_get_all(), app_order);
    gboolean has_apps = FALSE;
    for (GList *entry = apps; entry; entry = entry->next) {
        GAppInfo *app = entry->data;
        if (!g_app_info_should_show(app))
            continue;

        GtkWidget *item = gtk_menu_item_new_with_label(g_app_info_get_display_name(app));
        g_object_set_data_full(G_OBJECT(item), "os8-app", g_object_ref(app), g_object_unref);
        g_signal_connect(item, "activate", G_CALLBACK(launch_app), data);
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), item);
        gtk_widget_show(item);
        has_apps = TRUE;
    }
    g_list_free_full(apps, g_object_unref);

    if (has_apps) {
        GtkWidget *separator = gtk_separator_menu_item_new();
        gtk_menu_shell_append(GTK_MENU_SHELL(menu), separator);
        gtk_widget_show(separator);
    }
    GtkWidget *run = gtk_menu_item_new_with_label("Run Command…");
    g_signal_connect(run, "activate", G_CALLBACK(run_command), data);
    gtk_menu_shell_append(GTK_MENU_SHELL(menu), run);
    gtk_widget_show(run);
}

static void launch_dock_app(GtkButton *button, gpointer data)
{
    Desktop *desktop = data;
    const gchar *id = g_object_get_data(G_OBJECT(button), "os8-id");
    gchar *argv[] = { "python3", desktop->app_script, (gchar *)id, NULL };
    launch_command(GTK_WIDGET(button), argv);
}

static gchar *selected_wallpaper(const Desktop *desktop)
{
    g_autoptr(JsonParser) parser = json_parser_new();
    if (json_parser_load_from_file(parser, desktop->config_path, NULL)) {
        JsonNode *root = json_parser_get_root(parser);
        if (root && JSON_NODE_HOLDS_OBJECT(root)) {
            JsonNode *path = json_object_get_member(json_node_get_object(root), "wallpaper");
            if (path && JSON_NODE_HOLDS_VALUE(path) && json_node_get_value_type(path) == G_TYPE_STRING)
                return g_strdup(json_node_get_string(path));
        }
    }
    return g_strdup(desktop->default_wallpaper);
}

static GFileInfo *image_info(const gchar *path)
{
    g_autoptr(GFile) file = g_file_new_for_path(path);
    return g_file_query_info(file, "standard::size,time::modified,time::modified-usec",
                             G_FILE_QUERY_INFO_NONE, NULL, NULL);
}

static gboolean same_image(GFileInfo *a, GFileInfo *b)
{
    if (!a || !b)
        return a == b;

    return g_file_info_get_size(a) == g_file_info_get_size(b) &&
           g_file_info_get_attribute_uint64(a, G_FILE_ATTRIBUTE_TIME_MODIFIED) ==
           g_file_info_get_attribute_uint64(b, G_FILE_ATTRIBUTE_TIME_MODIFIED) &&
           g_file_info_get_attribute_uint32(a, G_FILE_ATTRIBUTE_TIME_MODIFIED_USEC) ==
           g_file_info_get_attribute_uint32(b, G_FILE_ATTRIBUTE_TIME_MODIFIED_USEC);
}

static gboolean update_desktop(gpointer data)
{
    Desktop *desktop = data;
    g_autoptr(GDateTime) now = g_date_time_new_now_local();
    g_autofree gchar *clock_text = g_date_time_format(now, "%a %H:%M");
    gtk_label_set_text(GTK_LABEL(desktop->clock), clock_text);

    g_autofree gchar *path = selected_wallpaper(desktop);
    g_autoptr(GFileInfo) info = image_info(path);
    if (g_strcmp0(path, desktop->wallpaper_path) != 0 ||
        !same_image(info, desktop->wallpaper_info)) {
        g_autoptr(GdkPixbuf) image = info ? gdk_pixbuf_new_from_file(path, NULL) : NULL;
        if (!image && g_strcmp0(path, desktop->default_wallpaper) != 0)
            image = gdk_pixbuf_new_from_file(desktop->default_wallpaper, NULL);
        g_clear_object(&desktop->wallpaper);
        desktop->wallpaper = image ? gdk_pixbuf_apply_embedded_orientation(image) : NULL;
        g_set_object(&desktop->wallpaper_info, info);
        g_free(desktop->wallpaper_path);
        desktop->wallpaper_path = g_steal_pointer(&path);
        gtk_widget_queue_draw(desktop->canvas);
    }
    return G_SOURCE_CONTINUE;
}

static gboolean draw_wallpaper(GtkWidget *widget, cairo_t *cr, gpointer data)
{
    Desktop *desktop = data;
    cairo_set_source_rgb(cr, 0.086, 0.149, 0.220);
    cairo_paint(cr);

    if (desktop->wallpaper) {
        gint width = gtk_widget_get_allocated_width(widget);
        gint height = gtk_widget_get_allocated_height(widget);
        gint image_width = gdk_pixbuf_get_width(desktop->wallpaper);
        gint image_height = gdk_pixbuf_get_height(desktop->wallpaper);
        gdouble scale = MAX((gdouble)width / image_width, (gdouble)height / image_height);
        cairo_translate(cr, (width - image_width * scale) / 2,
                        (height - image_height * scale) / 2);
        cairo_scale(cr, scale, scale);
        gdk_cairo_set_source_pixbuf(cr, desktop->wallpaper, 0, 0);
        cairo_pattern_set_extend(cairo_get_source(cr), CAIRO_EXTEND_PAD);
        cairo_paint(cr);
    }
    return FALSE;
}

static void position_session(GdkScreen *screen, gpointer data)
{
    Desktop *desktop = data;
    gint width, height;
    gdk_window_get_geometry(gdk_screen_get_root_window(screen), NULL, NULL, &width, &height);
    gtk_window_move(GTK_WINDOW(desktop->window), 0, 0);
    gtk_window_resize(GTK_WINDOW(desktop->window), width, height);
    gtk_window_move(GTK_WINDOW(desktop->dock_window), 0, height - PANEL_HEIGHT);
    gtk_window_resize(GTK_WINDOW(desktop->dock_window), width, PANEL_HEIGHT);
}

static void reserve_dock_space(GtkWidget *widget, gpointer data)
{
    (void)data;
    GdkWindow *window = gtk_widget_get_window(widget);
    gulong strut[] = { 0, 0, 0, PANEL_HEIGHT * gdk_window_get_scale_factor(window) };
    gdk_property_change(window, gdk_atom_intern_static_string("_NET_WM_STRUT"),
                        gdk_atom_intern_static_string("CARDINAL"), 32,
                        GDK_PROP_MODE_REPLACE, (const guchar *)strut, G_N_ELEMENTS(strut));
}

static GtkWidget *create_panel(Desktop *desktop)
{
    static const struct { const gchar *id, *name; } dock[] = {
        { "files", "Files" }, { "terminal", "Terminal" }, { "notes", "Notes" },
        { "calculator", "Calculator" }, { "appstore", "App Store" }
    };
    GtkWidget *panel = gtk_box_new(GTK_ORIENTATION_HORIZONTAL, 4);
    gtk_container_set_border_width(GTK_CONTAINER(panel), 5);

    desktop->start = gtk_menu_button_new();
    gtk_button_set_label(GTK_BUTTON(desktop->start), "Start");
    desktop->menu = gtk_menu_new();
    gtk_menu_button_set_popup(GTK_MENU_BUTTON(desktop->start), desktop->menu);
    g_signal_connect(desktop->menu, "show", G_CALLBACK(refresh_start_menu), desktop);
    gtk_box_pack_start(GTK_BOX(panel), desktop->start, FALSE, FALSE, 0);

    for (guint i = 0; i < G_N_ELEMENTS(dock); i++) {
        GtkWidget *button = gtk_button_new_with_label(dock[i].name);
        g_object_set_data(G_OBJECT(button), "os8-id", (gpointer)dock[i].id);
        g_signal_connect(button, "clicked", G_CALLBACK(launch_dock_app), desktop);
        gtk_box_pack_start(GTK_BOX(panel), button, FALSE, FALSE, 0);
    }
    GtkWidget *close = gtk_button_new_with_label(desktop->session ? "Log Out" : "Close");
    g_signal_connect_swapped(close, "clicked", G_CALLBACK(gtk_widget_destroy), desktop->window);
    gtk_box_pack_end(GTK_BOX(panel), close, FALSE, FALSE, 0);
    desktop->clock = gtk_label_new(NULL);
    gtk_box_pack_end(GTK_BOX(panel), desktop->clock, FALSE, FALSE, 8);
    return panel;
}

int main(int argc, char **argv)
{
    if (argc == 2 && g_str_equal(argv[1], "--help")) {
        puts("Usage: os8-desktop\nRun the OS8 desktop shell on X11.");
        return 0;
    }
    if (argc != 1) {
        fputs("Usage: os8-desktop\n", stderr);
        return 2;
    }

    gdk_set_allowed_backends("x11");
    if (!gtk_init_check(&argc, &argv)) {
        fputs("OS8 Desktop requires an X11 display.\n", stderr);
        return 1;
    }

    g_autofree gchar *program = g_find_program_in_path(argv[0]);
    g_autofree gchar *directory = g_path_get_dirname(program ? program : argv[0]);
    g_autofree gchar *source_script = g_build_filename(directory, "os8.py", NULL);
    gboolean from_source = g_file_test(source_script, G_FILE_TEST_IS_REGULAR);
    const gchar *config_dir = g_get_user_config_dir();
    g_autofree gchar *fallback_config = g_build_filename(g_get_home_dir(), ".config", NULL);
    Desktop desktop = {
        .session = g_strcmp0(g_getenv("OS8_SESSION"), "1") == 0,
        .app_script = from_source ? g_steal_pointer(&source_script) :
            g_build_filename(directory, "..", "lib", "os8-desktop", "os8.py", NULL),
        .default_wallpaper = from_source ?
            g_build_filename(directory, "..", "assets", "Wallpapers", "ducks.png", NULL) :
            g_build_filename(directory, "..", "lib", "os8-desktop", "wallpaper.png", NULL),
        .config_path = g_build_filename(g_path_is_absolute(config_dir) ? config_dir : fallback_config,
                                        "os8", "desktop.json", NULL),
    };

    desktop.window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
    gtk_window_set_title(GTK_WINDOW(desktop.window), "OS8 Desktop");
    gtk_window_set_default_size(GTK_WINDOW(desktop.window), 1050, 680);
    g_signal_connect(desktop.window, "destroy", G_CALLBACK(gtk_main_quit), NULL);
    desktop.canvas = gtk_drawing_area_new();
    g_signal_connect(desktop.canvas, "draw", G_CALLBACK(draw_wallpaper), &desktop);
    GtkWidget *panel = create_panel(&desktop);
    GdkScreen *screen = gtk_widget_get_screen(desktop.window);

    if (desktop.session) {
        gtk_window_set_type_hint(GTK_WINDOW(desktop.window), GDK_WINDOW_TYPE_HINT_DESKTOP);
        gtk_window_set_decorated(GTK_WINDOW(desktop.window), FALSE);
        gtk_window_set_accept_focus(GTK_WINDOW(desktop.window), FALSE);
        gtk_container_add(GTK_CONTAINER(desktop.window), desktop.canvas);

        desktop.dock_window = gtk_window_new(GTK_WINDOW_TOPLEVEL);
        gtk_window_set_title(GTK_WINDOW(desktop.dock_window), "OS8 Desktop Dock");
        gtk_window_set_type_hint(GTK_WINDOW(desktop.dock_window), GDK_WINDOW_TYPE_HINT_DOCK);
        gtk_window_set_decorated(GTK_WINDOW(desktop.dock_window), FALSE);
        gtk_window_set_deletable(GTK_WINDOW(desktop.dock_window), FALSE);
        gtk_window_set_keep_above(GTK_WINDOW(desktop.dock_window), TRUE);
        g_signal_connect(desktop.dock_window, "realize", G_CALLBACK(reserve_dock_space), NULL);
        gtk_container_add(GTK_CONTAINER(desktop.dock_window), panel);
        g_signal_connect(screen, "size-changed", G_CALLBACK(position_session), &desktop);
        position_session(screen, &desktop);
    } else {
        GtkWidget *layout = gtk_box_new(GTK_ORIENTATION_VERTICAL, 0);
        gtk_box_pack_start(GTK_BOX(layout), desktop.canvas, TRUE, TRUE, 0);
        gtk_box_pack_end(GTK_BOX(layout), panel, FALSE, FALSE, 0);
        gtk_container_add(GTK_CONTAINER(desktop.window), layout);
    }

    update_desktop(&desktop);
    guint timer = g_timeout_add_seconds(1, update_desktop, &desktop);
    gtk_widget_show_all(desktop.window);
    if (desktop.dock_window)
        gtk_widget_show_all(desktop.dock_window);
    gtk_main();
    g_source_remove(timer);
    g_signal_handlers_disconnect_by_data(screen, &desktop);
    if (desktop.dock_window)
        gtk_widget_destroy(desktop.dock_window);
    g_clear_object(&desktop.wallpaper);
    g_clear_object(&desktop.wallpaper_info);
    g_free(desktop.wallpaper_path);
    g_free(desktop.default_wallpaper);
    g_free(desktop.config_path);
    g_free(desktop.app_script);
    return 0;
}
