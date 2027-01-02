package dev.skyforge.ai.heart;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import dev.skyforge.ai.NanoPilot;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.ai.view.Sleek;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.Suit;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.gui.screens.inventory.InventoryScreen;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.decoration.ArmorStand;
import net.minecraft.world.item.ItemStack;

/** Which suit to fly from here, and which to leave on its own autopilot. */
public class RemoteScreen extends Screen {
   private static final int WIDE = 340, TALL = 206, ROWS = 6, ROW = 24, CYAN = 0xFF7FD8FF;
   private static JsonObject now;
   private int x, y, first, picked, clock;
   private String said = "";
   private ArmorStand stand;
   private int shown = -2;

   private RemoteScreen() {
      super(Component.literal("Remote control"));
   }

   public static void open() {
      now = null;
      Minecraft.getInstance().setScreen(new RemoteScreen());
      ForgeClient.ask(-1, "remote", "list");
   }

   public static void told(JsonObject o) {
      now = o;
      if (Minecraft.getInstance().screen instanceof RemoteScreen s) {
         s.rebuildWidgets();
      }
   }

   public void say(String text) {
      said = text;
   }

   private static JsonArray list() {
      return now == null ? new JsonArray() : now.getAsJsonArray("list");
   }

   private static boolean flying() {
      return RemoteState.on();
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      JsonArray all = list();
      picked = Mth.clamp(picked, 0, Math.max(0, all.size() - 1));
      if (flying()) {
         addRenderableWidget(Sleek.of(NanoPilot.on() ? "Autopilot: on" : "Autopilot: off", x + 12, y + 74, 150, 20, b -> {
            NanoPilot.flip(minecraft.player);
            if (NanoPilot.on()) {
               onClose();
            } else {
               rebuildWidgets();
            }
         }).on(NanoPilot::on));
         addRenderableWidget(Sleek.of("Come home", x + 12, y + 100, 150, 20, b -> leave("home")).strong());
         addRenderableWidget(Sleek.of("Come home, suit fights on", x + 12, y + 126, 150, 20, b -> leave("stay")));
         return;
      }
      for (int i = first; i < Math.min(all.size(), first + ROWS); i++) {
         int k = i;
         JsonObject o = all.get(i).getAsJsonObject();
         addRenderableWidget(Sleek.of("", x + 8, y + 28 + (i - first) * ROW, 196, ROW - 3, b -> {
            picked = k;
            rebuildWidgets();
         }).left().on(() -> picked == k));
         o.addProperty("row", i);
      }
      if (all.isEmpty()) {
         return;
      }
      JsonObject o = all.get(picked).getAsJsonObject();
      boolean able = o.get("no").getAsString().isEmpty(), awake = o.has("awake"), auto = awake && o.get("auto").getAsBoolean();
      Sleek fly = Sleek.of("Fly it from here", x + 214, y + TALL - 46, 118, 18, b -> {
         ForgeClient.ask(0, "remote", "fly:" + o.get("id").getAsString());
         onClose();
      }).strong();
      fly.active = able;
      addRenderableWidget(fly);
      Sleek go = Sleek.of(auto ? "Autopilot: on" : "Autopilot: off", x + 214, y + TALL - 25, 118, 16, b -> {
         ForgeClient.ask(0, "remote", "auto:" + o.get("id").getAsString());
         clock = 0;
      }).on(() -> auto);
      go.active = awake && (able || auto);
      addRenderableWidget(go);
   }

   private void leave(String how) {
      NanoPilot.hush();
      ForgeClient.ask(0, "remote", how);
      onClose();
   }

   @Override
   public void tick() {
      if (++clock % 20 == 6) {
         ForgeClient.ask(-1, "remote", "list");
      }
   }

   @Override
   public boolean mouseScrolled(double mx, double my, double sx, double sy) {
      first = Mth.clamp(first - (int)Math.signum(sy), 0, Math.max(0, list().size() - ROWS));
      rebuildWidgets();
      return true;
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      super.renderBackground(g, mx, my, partial);
      Sleek.tint = CYAN;
      Sleek.panel(g, x, y, WIDE, TALL, CYAN);
      g.drawString(font, "REMOTE CONTROL", x + 8, y + 6, CYAN);
      String heart = now == null ? "" : now.get("heart").getAsString();
      Ink.right(g, now == null ? "Looking for your suits" : heart.isEmpty() ? "No core in your heart slot" : "Heart: " + heart, x + WIDE - 8, y + 6, 0.9F, heart.isEmpty() ? 0xFFFFB060 : 0xFFC4D3DF);
   }

   @Override
   public void render(GuiGraphics g, int mx, int my, float partial) {
      super.render(g, mx, my, partial);
      JsonArray all = list();
      float time = (System.currentTimeMillis() % 1000000) / 50F;
      if (flying()) {
         String name = now == null ? "" : now.get("flying").getAsString();
         Ink.text(g, "You are flying", x + 12, y + 34, 0.9F, 0xFF93A1B0);
         Ink.text(g, name, x + 12, y + 46, 1.3F, 0xFFFFFFFF);
         radar(g, x + 250, y + 112, 62, time);
         Ink.centre(g, minecraft.player == null ? "" : RemoteState.words(minecraft.player), x + 250, y + 184, 0.9F, 0xFFC4D3DF);
         return;
      }
      if (all.isEmpty()) {
         radar(g, x + WIDE / 2F, y + 96, 48, time);
         Ink.centre(g, now == null ? "" : "No suit is standing anywhere. Hold R to step out of one.", x + WIDE / 2F, y + 160, 0.95F, 0xFFC4D3DF);
         return;
      }
      for (int i = first; i < Math.min(all.size(), first + ROWS); i++) {
         JsonObject o = all.get(i).getAsJsonObject();
         boolean able = o.get("no").getAsString().isEmpty(), auto = o.has("auto") && o.get("auto").getAsBoolean();
         int top = y + 28 + (i - first) * ROW, far = o.get("far").getAsInt();
         g.fill(x + 13, top + 5, x + 17, top + 16, auto ? 0xFF6BFFB0 : able ? CYAN : 0xFF56616E);
         Ink.text(g, font.plainSubstrByWidth(o.get("name").getAsString(), 150), x + 22, top + 3, 1, able ? 0xFFFFFFFF : 0xFF8FA0AE);
         Ink.text(g, font.plainSubstrByWidth(auto ? "On autopilot" : able ? "Ready with " + o.get("with").getAsString() : o.get("no").getAsString(), 210), x + 22, top + 13, 0.72F, auto ? 0xFF6BFFB0 : able ? 0xFF9FCBE0 : 0xFFD79A5C);
         Ink.right(g, far < 0 ? o.get("world").getAsString() : far + " m", x + 200, top + 4, 0.72F, 0xFF93A1B0);
      }
      Sleek.scroll(g, x + 206, y + 28, ROWS * ROW - 3, first, ROWS, all.size());
      JsonObject o = all.get(Math.min(picked, all.size() - 1)).getAsJsonObject();
      int kind = o.has("kind") ? o.get("kind").getAsInt() : -1;
      if (kind != shown) {
         shown = kind;
         stand = null;
         if (kind >= 0 && minecraft.level != null) {
            stand = new ArmorStand(minecraft.level, 0, 0, 0);
            stand.setShowArms(true);
            stand.setNoBasePlate(true);
            ModContent.ARMOR.get(Suit.values()[kind]).forEach((type, item) -> stand.setItemSlot(type.getSlot(), new ItemStack(item.get())));
         }
      }
      g.pose().pushPose();
      g.pose().translate(x + 273, y + 142, 0);
      g.pose().scale(1, 0.3F, 1);
      Ink.glow(g, 0, 0, 40, 1.6F, time * 0.004F, 0.75F, CYAN, 4);
      Ink.arc(g, 0, 0, 47, 1, -time * 0.006F, 0.4F, Ink.fade(CYAN, 0.6F));
      g.pose().popPose();
      if (stand != null) {
         float turn = (System.currentTimeMillis() % 9000) / 9000F * Mth.TWO_PI;
         InventoryScreen.renderEntityInInventoryFollowsMouse(g, x + 214, y + 24, x + 332, y + 150, 50, 0.0625F, x + 273 + Mth.sin(turn) * 90, y + 70, stand);
      } else {
         radar(g, x + 273, y + 84, 40, time);
      }
      if (!said.isEmpty()) {
         int n = 0;
         for (var part : font.split(Component.literal(said), 196)) {
            if (n < 2) {
               g.drawString(font, part, x + 8, y + TALL - 24 + n++ * 10, 0xFFFFD27A, false);
            }
         }
      }
   }

   private static void radar(GuiGraphics g, float cx, float cy, float r, float time) {
      for (int i = 1; i <= 3; i++) {
         Ink.arc(g, cx, cy, r * i / 3, 1, 0, 1, Ink.fade(CYAN, 0.3F));
      }
      Ink.band(g, cx, cy, 0, r, time * 0.01F, 0.18F, Ink.fade(CYAN, 0.35F), Ink.fade(CYAN, 0.1F), 0, 1);
      Ink.ticks(g, cx, cy, r + 3, 3, 0, 1, 36, Ink.fade(CYAN, 0.5F), 1);
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
