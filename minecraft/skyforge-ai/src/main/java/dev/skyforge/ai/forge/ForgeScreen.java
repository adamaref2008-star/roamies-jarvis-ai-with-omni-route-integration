package dev.skyforge.ai.forge;

import dev.skyforge.ai.Link;
import dev.skyforge.ai.SuitLink;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.ai.view.Sleek;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import java.nio.file.Path;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.util.FormattedCharSequence;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.item.ItemStack;

/** Everything that has been designed in this world, and a line to ask for something new. */
public class ForgeScreen extends Screen {
   private static final int WIDE = 380, TALL = 232, ROWS = 10;
   private static final String[] TABS = {"Suits", "Cores", "Mechanics"};
   private static int tab;
   private static String picked = "", asked = "";
   private final List<Button> rows = new ArrayList<>();
   private int first, x, y;
   private String said = "";
   private boolean sure;
   private ArmorStand stand;
   private EditBox ask;
   private Button outline, pattern, build, print, remove, connect, fires;
   private boolean was = Link.up();
   private static String picture;

   public ForgeScreen() {
      super(Component.literal("The Forge"));
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      for (int i = 0; i < TABS.length; i++) {
         int k = i;
         addRenderableWidget(Sleek.of(TABS[i], x + 6 + i * 62, y + 18, 60, 16, b -> {
            tab = k;
            first = 0;
            pick("");
            refresh();
         }).on(() -> tab == k));
      }
      ask = Sleek.box(x + 7, y + TALL - 22, WIDE - 140, 16, "Ask");
      ask.setMaxLength(2000);
      ask.setHint(Component.literal(Link.up() ? "Tell " + Link.name + " what to make, or give a picture" : "Connect the assistant to design new ones"));
      ask.setValue(asked);
      ask.setResponder(s -> asked = s);
      addRenderableWidget(ask);
      addRenderableWidget(Sleek.of("Make it", x + WIDE - 62, y + TALL - 22, 56, 16, b -> send()).strong());
      addRenderableWidget(Sleek.of("Paste image", x + WIDE - 132, y + TALL - 22, 67, 16, b -> {
         if (!paste()) {
            said = "Copy a picture, or a link to one, first.";
         }
      }));
      build = addRenderableWidget(Sleek.of("Build", x + 256, y + TALL - 44, 40, 16, b -> {
         ForgeClient.ask(0, "build", picked);
         if (tab == 0) {
            onClose();
         }
      }));
      print = addRenderableWidget(Sleek.of("Print", x + 298, y + TALL - 44, 34, 16, b -> {
         ForgeClient.ask(0, "print", picked);
         onClose();
      }));
      remove = addRenderableWidget(Sleek.of("Delete", x + 334, y + TALL - 44, 40, 16, b -> {
         if (sure) {
            ForgeClient.ask(0, "remove", picked);
         }
         sure = !sure;
         refresh();
      }));
      outline = addRenderableWidget(Sleek.of("Shape", x + 134, y + 43, 54, 14, b -> restyle(false)));
      fires = addRenderableWidget(Sleek.of("Fires", x + 192, y + 43, 54, 14, b -> suits().stream().filter(s -> s.displayName.equals(picked)).findFirst().ifPresent(s -> minecraft.setScreen(CoreScreen.fires(s)))));
      pattern = addRenderableWidget(Sleek.of("Light", x + 192, y + 43, 54, 14, b -> restyle(true)));
      addRenderableWidget(Sleek.of("Design by hand", x + 256, y + TALL - 62, 118, 16, b -> minecraft.setScreen(new BenchScreen())));
      addRenderableWidget(Sleek.of("Schematics", x + WIDE - 132, y + 3, 66, 13, b -> minecraft.setScreen(new dev.skyforge.ai.house.Drafts())));
      addRenderableWidget(Sleek.of("Display", x + WIDE - 182, y + 3, 47, 13, b -> minecraft.setScreen(new dev.skyforge.ai.view.LookScreen())));
      addRenderableWidget(Sleek.of("Suit", x + WIDE - 226, y + 3, 42, 13, b -> dev.skyforge.ai.view.FlightScreen.open()));
      connect = addRenderableWidget(Sleek.of("Connect", x + WIDE - 62, y + 3, 56, 13, b -> Link.retry()));
      refresh();
   }

   @Override
   public void tick() {
      boolean up = Link.up();
      connect.visible = !up;
      if (up != was) {
         was = up;
         said = up ? Link.name + " is connected" : "";
         ask.setHint(Component.literal(up ? "Tell " + Link.name + " what to make, or give a picture" : "Connect the assistant to design new ones"));
      }
   }

   /** The next outline or pattern of light for the picked core. */
   private void restyle(boolean design) {
      var o = new com.google.gson.JsonObject();
      o.addProperty("op", "core_look");
      o.addProperty("name", picked);
      if (design) {
         o.addProperty("design", true);
      }
      ForgeClient.ask(0, o);
   }

   private void send() {
      String text = ask.getValue().strip();
      if (picture != null) {
         if (Link.up()) {
            Link.picture(picture, text);
            said = Link.name + " is studying your picture";
            picture = null;
            ask.setValue("");
         } else {
            said = "The assistant is not connected.";
         }
         return;
      }
      if (text.isEmpty()) {
         return;
      }
      var link = java.util.regex.Pattern.compile("(https?://|data:image/)\\S+").matcher(text);
      if (link.find()) {                                // an address typed or pasted in among the words
         if (Link.up()) {
            Link.picture(link.group(), text.replace(link.group(), "").strip());
         }
         ask.setValue("");
         said = Link.up() ? Link.name + " is fetching that picture" : "The assistant is not connected.";
         return;
      }
      SuitLink.typed(text);
      ask.setValue("");
      said = Link.up() ? Link.name + " is on it..." : "The assistant is not connected.";
   }

   /** A picture dragged from the desktop onto the game window. */
   @Override
   public void onFilesDrop(List<Path> files) {
      for (Path f : files) {
         if (dev.skyforge.ai.house.Drafts.isOne(f)) {
            var drafts = new dev.skyforge.ai.house.Drafts();
            minecraft.setScreen(drafts);
            drafts.take(f);
            return;
         }
         if (f.toString().toLowerCase(java.util.Locale.ROOT).matches(".*\\.(png|jpe?g|jfif|webp|avif|bmp|gif|tiff?)")) {
            hold(f.toAbsolutePath().toString(), "Picture ready: " + f.getFileName());
            return;
         }
      }
      said = "Drop a picture or a schematic.";
   }

   private void hold(String where, String news) {
      picture = where;
      said = news;
      ask.setHint(Component.literal("Any changes? Then press Make it"));
      setFocused(ask);
   }

   /** What was copied in the browser: the picture itself, or the address of one. */
   private boolean paste() {
      String text = minecraft.keyboardHandler.getClipboard().strip();
      if (text.matches("https?://\\S+")) {
         hold(text, "Link ready: " + font.plainSubstrByWidth(text.replaceFirst("^https?://(www\\.)?", ""), 90));
         return true;
      }
      if (text.isEmpty() || text.startsWith("data:image/")) {
         hold("clipboard", "The copied picture is ready");
         return true;
      }
      return false;
   }

   @Override
   public boolean keyPressed(int key, int scan, int mods) {
      if (isPaste(key) && tab == 0 && paste()) {
         return true;
      }
      if ((key == 257 || key == 335) && ask.isFocused()) {
         send();
         return true;
      }
      return super.keyPressed(key, scan, mods);
   }

   @Override
   public boolean mouseScrolled(double mx, double my, double sx, double sy) {
      first = Mth.clamp(first - (int)Math.signum(sy), 0, Math.max(0, names().size() - ROWS));
      refresh();
      return true;
   }

   /** What was designed first, then Skyforge's own. */
   private static List<Suit> suits() {
      List<Suit> all = new ArrayList<>(Forge.made());
      for (Suit s : Suit.values()) {
         if (Forge.stock(s.displayName) == s) {
            all.add(s);
         }
      }
      return all;
   }

   private static List<String> names() {
      return switch (tab) {
         case 0 -> suits().stream().map(s -> s.displayName).toList();
         case 1 -> Forge.cores().values().stream().map(c -> c.name).toList();
         default -> Forge.mechanics().values().stream().map(Power::name).toList();
      };
   }

   void told(String text) {
      said = text;
   }

   private void pick(String name) {
      picked = name;
      sure = false;
      stand = null;
   }

   void refresh() {
      List<String> all = names();
      if (!all.contains(picked)) {
         pick(all.isEmpty() ? "" : all.get(0));
      }
      rows.forEach(this::removeWidget);
      rows.clear();
      for (int i = first; i < Math.min(all.size(), first + ROWS); i++) {
         String n = all.get(i);
         Button b = Sleek.of(n, x + 6, y + 40 + (i - first) * 15, 118, 14, k -> {
            pick(n);
            refresh();
         }).on(() -> n.equals(picked)).left();
         rows.add(addRenderableWidget(b));
      }
      print.visible = tab == 0;
      fires.visible = tab == 0 && suits().stream().anyMatch(s -> s.displayName.equals(picked) && Forge.of(s) != null);
      outline.visible = pattern.visible = tab == 1 && Forge.changeable(picked);
      build.active = !picked.isEmpty();
      print.active = remove.active = build.active && (tab != 0 || Forge.stock(picked) == null) && !(tab == 1 && picked.equals("Nano Core"));
      build.setMessage(Component.literal(tab == 0 ? "Wear" : tab == 1 ? "Make" : "Fit"));
      remove.setMessage(Component.literal(sure ? "Sure?" : "Delete"));
      Suit suit = tab == 0 ? suits().stream().filter(s -> s.displayName.equals(picked)).findFirst().orElse(null) : null;
      if (tab == 1) {                                   // a core with a suit inside shows the suit
         int inner = Forge.cores().values().stream().filter(k -> k.name.equals(picked)).findFirst().map(Forge::living).orElse(-1);
         suit = inner < 0 ? null : Forge.suit(inner);
      }
      stand = null;
      if (suit != null && minecraft != null && minecraft.level != null) {
         stand = new ArmorStand(minecraft.level, 0, 0, 0);
         stand.setShowArms(true);
         stand.setNoBasePlate(true);
         ModContent.ARMOR.get(suit).forEach((type, item) -> stand.setItemSlot(type.getSlot(), new ItemStack(item.get())));
      }
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      super.renderBackground(g, mx, my, partial);
      Blueprint b = tab == 0 ? Forge.made().stream().map(Forge::of).filter(k -> k != null && k.name.equals(picked)).findFirst().orElse(null) : null;
      CoreSpec c = tab == 1 ? Forge.cores().values().stream().filter(k -> k.name.equals(picked)).findFirst().orElse(null) : null;
      Power m = tab == 2 ? Forge.mechanics().values().stream().filter(k -> k.name().equals(picked)).findFirst().orElse(null) : null;
      int tint = 0xFF000000 | (b != null ? b.glow : c != null ? c.colour : 0x4FE8FF);
      Sleek.tint = tint;
      Sleek.panel(g, x, y, WIDE, TALL, tint);
      Sleek.scroll(g, x + 126, y + 40, ROWS * 15 - 1, first, ROWS, names().size());
      Sleek.entry(g, ask, x + 7, y + TALL - 22, WIDE - 140, 16);
      g.drawString(font, "THE FORGE", x + 7, y + 6, tint);
      g.fillGradient(x + 130, y + 40, x + 250, y + TALL - 28, 0x08FFFFFF, Ink.fade(tint, 0.16F));
      g.fill(x + 130, y + TALL - 29, x + 250, y + TALL - 28, Ink.fade(tint, 0.6F));
      if (stand != null) {
         float turn = (System.currentTimeMillis() % 8000) / 8000F * Mth.TWO_PI;
         int cx = x + 190, cy = y + 118;
         InventoryScreen.renderEntityInInventoryFollowsMouse(g, x + 130, y + 42, x + 250, y + TALL - 30, b != null && b.size > 1.2F ? 56 : 62, 0.0625F,
            cx + Mth.sin(turn) * 90, cy - 20, stand);
         if (c != null) {
            g.flush();
            g.pose().pushPose();
            g.pose().translate(x + 147, y + 58, 200);
            g.pose().scale(1, 1, 0.2F);
            Heart.show(g.pose(), g.bufferSource().getBuffer(SuitTypes.ENERGY), c, 11, (System.currentTimeMillis() % 1000000) / 50F);
            g.pose().popPose();
            g.flush();
            g.drawCenteredString(font, "NANO SUIT INSIDE", x + 190, y + TALL - 40, tint);
         }
      } else if (c != null) {
         float time = (System.currentTimeMillis() % 1000000) / 50F;
         Ink.band(g, x + 190, y + 112, 0, 54, 0, 1, 0x70000000 | Skins.mix(0, c.colour, 0.35F), 0x00000000, 1, 1);
         Ink.arc(g, x + 190, y + 112, 52, 1, time * 0.003F, 0.7F, 0x60000000 | c.colour);
         g.flush();
         g.pose().pushPose();
         g.pose().translate(x + 190, y + 112, 60);
         g.pose().mulPose(com.mojang.math.Axis.YP.rotation(0.35F * Mth.sin(time * 0.04F)));
         g.pose().scale(1, 1, 0.2F);
         Heart.show(g.pose(), g.bufferSource().getBuffer(SuitTypes.ENERGY), c, 36, time);
         g.pose().popPose();
         g.flush();
         g.drawCenteredString(font, Heart.nano(c) ? "MADE FOR NANO SUITS" : "TIER " + c.tier, x + 190, y + 178, tint);
      } else if (m != null) {
         g.drawCenteredString(font, m.when().toUpperCase(), x + 190, y + 100, tint);
         g.drawCenteredString(font, String.join(" + ", m.effects()).replace('_', ' '), x + 190, y + 114, 0xFFE8F2FA);
      } else {
         g.drawCenteredString(font, "Nothing here yet", x + 190, y + 106, 0xFF7C8796);
      }
      int line = y + 22, left = x + 256;
      g.drawString(font, font.plainSubstrByWidth(picked, 118), left, line, 0xFFFFFFFF);
      line += 14;
      String story = b != null ? b.story : c != null ? c.story : "";
      if (!story.isEmpty()) {
         line = text(g, story, left, line, 0xFF93A1B0, 4) + 3;
      }
      if (tab == 0 && b == null && Forge.stock(picked) != null) {
         line = text(g, "One of Skyforge's own suits. Craft its pieces on a crafting table or build it at the Workshop, or press Wear in creative.", left, line, 0xFF93A1B0, 6);
      }
      for (String f : b != null ? b.facts() : c != null ? c.facts() : m != null ? facts(m) : List.<String>of()) {
         line = text(g, f, left, line, 0xFFD5E0EA, 2);
      }
      line += 3;
      String news = Link.up() ? said : Link.why();
      if (!news.isEmpty()) {
         // a strip across the foot of the picture, clear of every button
         var lines = font.split(net.minecraft.network.chat.Component.literal(news), 112);
         int n = Math.min(3, lines.size()), top = y + TALL - 32 - n * 10;
         g.pose().pushPose();
         g.pose().translate(0, 0, 400);
         g.fill(x + 131, top - 3, x + 249, y + TALL - 30, 0xD8080D15);
         for (int i = 0; i < n; i++) {
            g.drawString(font, lines.get(i), x + 134, top + i * 10, 0xFFFFD27A, false);
         }
         g.pose().popPose();
      }
   }

   private static List<String> facts(Power m) {
      return List.of("Strength " + m.strength(), "Reach " + m.radius(), "Lasts " + m.seconds() + " s", "Cooldown " + m.cooldown() + " s", "Power use " + m.energy());
   }

   private int text(GuiGraphics g, String s, int left, int line, int colour, int most) {
      int n = 0;
      for (FormattedCharSequence part : font.split(Component.literal(s), 118)) {
         if (n++ < most) {
            g.drawString(font, part, left, line, colour);
            line += 10;
         }
      }
      return line;
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
