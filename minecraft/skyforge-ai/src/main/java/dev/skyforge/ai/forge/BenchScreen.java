package dev.skyforge.ai.forge;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.mojang.blaze3d.platform.Lighting;
import com.mojang.blaze3d.vertex.PoseStack;
import com.mojang.math.Axis;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.client.SuitModel;
import dev.skyforge.client.SuitRender;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.Weapon;
import java.util.ArrayList;
import java.util.List;
import java.util.Map;
import java.util.Random;
import java.util.TreeMap;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.AbstractWidget;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.client.renderer.RenderType;
import net.minecraft.client.renderer.texture.OverlayTexture;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;

/** Designing a suit by hand at the machine: pick a body for each piece, paint it, set its numbers, print it. */
public class BenchScreen extends Screen {
   private static final int WIDE = 404, TALL = 226;
   private static final EquipmentSlot[] SLOTS = {EquipmentSlot.HEAD, EquipmentSlot.CHEST, EquipmentSlot.LEGS, EquipmentSlot.FEET};
   private static final String[] PIECE = {"Helmet", "Chest", "Legs", "Boots"}, FIELD = {"head_from", "body", "legs_from", "boots_from"};
   private static final String[] PAINT = {"primary", "secondary", "accent", "dark", "glow"}, PATTERN = {"plain", "stripes", "panels", "camo", "circuit", "scales", "fade"};
   private static final int[] INK = {0xB3261E, 0xE8B93A, 0xF08A24, 0x2F7D3B, 0x1F9C9C, 0x2457C5, 0x5B34B0, 0xC23A8C, 0xF1F3F6, 0x9AA3AE, 0x474E59, 0x14171D, 0x6B4226, 0x7FE8FF, 0x8CFF6A, 0xFF5A3C};
   private static final String[] STAT = {"power", "recharge", "speed", "agility", "armour", "damage", "punch", "jump", "missiles"};
   private static final String[] POWERS = {
      "{\"name\":\"Shockwave\",\"trigger\":\"key\",\"effects\":[\"shockwave\"],\"strength\":6,\"radius\":8}",
      "{\"name\":\"Shield wall\",\"trigger\":\"key\",\"effects\":[\"shield\",\"resistance\"],\"strength\":6,\"seconds\":10}",
      "{\"name\":\"Storm call\",\"trigger\":\"key\",\"where\":\"aim\",\"effects\":[\"lightning\"],\"strength\":6,\"radius\":5}",
      "{\"name\":\"Deep freeze\",\"trigger\":\"key\",\"effects\":[\"freeze\",\"slow\"],\"strength\":6,\"radius\":8,\"seconds\":8}",
      "{\"name\":\"Blink\",\"trigger\":\"key\",\"where\":\"self\",\"effects\":[\"blink\"],\"strength\":6}",
      "{\"name\":\"Self repair\",\"trigger\":\"always\",\"where\":\"self\",\"effects\":[\"repair\"],\"strength\":3}",
      "{\"name\":\"Last stand\",\"trigger\":\"low_health\",\"where\":\"self\",\"effects\":[\"heal\",\"shield\"],\"strength\":7}",
      "{\"name\":\"Ghost\",\"trigger\":\"sneaking\",\"where\":\"self\",\"effects\":[\"invisible\"],\"strength\":4}"};
   /** Kept while the game runs, so closing the screen loses nothing. */
   private static final Map<String, Integer> NUMBERS = new TreeMap<>();
   private static final Suit[] PARTS = {Suit.VANGUARD, Suit.VANGUARD, Suit.VANGUARD, Suit.VANGUARD};
   private static final int[] COLOURS = {0x2457C5, 0xD9DDE3, 0xE8B93A, 0x14171D, 0x7FE8FF};
   private static final List<Weapon> GUNS = new ArrayList<>(List.of(Weapon.PULSE));
   private static final List<Integer> CHOSEN = new ArrayList<>();
   private static String name = "";
   private static int paint, pattern, space;
   private Blueprint trial;
   private int x, y;
   private float turn = 0.5F, hue, sat = 0.75F, val = 0.8F;
   private boolean spinning = true, stale = true;
   private String said = "";

   public BenchScreen() {
      super(Component.literal("Design bench"));
   }

   private static List<Suit> stock() {
      List<Suit> all = new ArrayList<>();
      for (Suit s : Suit.values()) {
         if (Forge.stock(s.displayName) == s) {
            all.add(s);
         }
      }
      return all;
   }

   private JsonObject spec() {
      JsonObject o = new JsonObject();
      o.addProperty("name", name.isBlank() ? "My suit" : name);
      o.addProperty("story", "Put together by hand at the Suit Printer.");
      for (int i = 0; i < 4; i++) {
         o.addProperty(FIELD[i], PARTS[i].id);
      }
      for (int i = 0; i < 5; i++) {
         o.addProperty(PAINT[i], Spec.hex(COLOURS[i]));
      }
      o.addProperty("pattern", PATTERN[pattern]);
      for (String s : STAT) {
         o.addProperty(s, NUMBERS.getOrDefault(s, start(s)));
      }
      o.addProperty("homing", true);
      o.addProperty("core", Math.max(PARTS[1].coreTier(), space > 2 ? 3 : 1));
      o.addProperty("space", space);
      o.addProperty("ice_proof", space > 0);
      JsonArray w = new JsonArray(), p = new JsonArray();
      GUNS.forEach(g -> w.add(g.name().toLowerCase(java.util.Locale.ROOT)));
      CHOSEN.forEach(i -> p.add(com.google.gson.JsonParser.parseString(POWERS[i])));
      o.add("weapons", w);
      o.add("powers", p);
      return o;
   }

   private static int start(String stat) {
      return stat.equals("punch") || stat.equals("jump") || stat.equals("missiles") ? 0 : 5;
   }

   private static int most(String stat) {
      return stat.equals("missiles") ? 16 : 10;
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      List<Suit> all = stock();
      for (int i = 0; i < 4; i++) {
         int k = i;
         small("<", x + 8, y + 32 + i * 16, 12, b -> swap(all, k, -1));
         small(">", x + 114, y + 32 + i * 16, 12, b -> swap(all, k, 1));
      }
      small(label(), x + 8, y + 158, 118, b -> {
         pattern = (pattern + 1) % PATTERN.length;
         b.setMessage(Component.literal(label()));
         stale = true;
      });
      small("Surprise me", x + 8, y + 173, 118, b -> chance(all));
      EditBox box = new EditBox(font, x + 136, y + TALL - 36, 122, 14, Component.literal("Name"));
      box.setMaxLength(24);
      box.setHint(Component.literal("Name your suit"));
      box.setValue(name);
      box.setResponder(s -> name = s);
      addRenderableWidget(box);
      small("PRINT IT", x + 136, y + TALL - 19, 122, b -> print());
      small("Ask the assistant", x + 8, y + TALL - 19, 118, b -> minecraft.setScreen(new ForgeScreen()));
      for (int i = 0; i < STAT.length; i++) {
         addRenderableWidget(new Bar(x + 268, y + 22 + i * 10, 128, STAT[i]));
      }
      int n = 0;
      for (Weapon w : Weapon.values()) {
         if (w != Weapon.NONE) {
            Chip c = new Chip(x + 268 + n % 2 * 65, y + 124 + n / 2 * 11, w.label, () -> GUNS.contains(w), () -> {
               if (!GUNS.remove(w)) {
                  GUNS.add(w);
               }
               if (GUNS.isEmpty()) {
                  GUNS.add(Weapon.PULSE);
               }
            });
            addRenderableWidget(c);
            n++;
         }
      }
      int top = y + 124 + (n + 1) / 2 * 11 + 11;
      for (int i = 0; i < POWERS.length; i++) {
         Integer k = i;
         String title = com.google.gson.JsonParser.parseString(POWERS[i]).getAsJsonObject().get("name").getAsString();
         addRenderableWidget(new Chip(x + 268 + i % 2 * 65, top + i / 2 * 11, title, () -> CHOSEN.contains(k), () -> {
            if (!CHOSEN.remove(k) && CHOSEN.size() < 5) {
               CHOSEN.add(k);
            }
         }));
      }
      small(range(), x + 268, y + TALL - 16, 128, b -> {
         space = space == 0 ? 2 : space == 4 ? 0 : space + 1;
         b.setMessage(Component.literal(range()));
      });
   }

   private static String label() {
      return "Pattern: " + PATTERN[pattern];
   }

   private static String range() {
      return space == 0 ? "Space: stays on Earth" : space == 2 ? "Space: Moon and Mars" : space == 3 ? "Space: inner planets" : "Space: every planet";
   }

   private void small(String text, int x, int y, int w, Button.OnPress go) {
      addRenderableWidget(Button.builder(Component.literal(text), go).bounds(x, y, w, 14).build());
   }

   private void swap(List<Suit> all, int i, int by) {
      PARTS[i] = all.get(Math.floorMod(all.indexOf(PARTS[i]) + by, all.size()));
      stale = true;
   }

   private void chance(List<Suit> all) {
      Random r = new Random();
      Suit main = all.get(r.nextInt(all.size()));
      for (int i = 0; i < 4; i++) {
         PARTS[i] = r.nextInt(3) == 0 ? all.get(r.nextInt(all.size())) : main;
      }
      float h = r.nextFloat();
      COLOURS[0] = Mth.hsvToRgb(h, 0.55F + r.nextFloat() * 0.4F, 0.35F + r.nextFloat() * 0.5F) & 0xFFFFFF;
      COLOURS[1] = r.nextBoolean() ? 0xD9DDE3 : Mth.hsvToRgb((h + 0.08F) % 1, 0.4F, 0.3F) & 0xFFFFFF;
      COLOURS[2] = Mth.hsvToRgb((h + 0.5F) % 1, 0.7F, 0.9F) & 0xFFFFFF;
      COLOURS[4] = Mth.hsvToRgb((h + 0.42F + r.nextFloat() * 0.2F) % 1, 0.5F, 1) & 0xFFFFFF;
      pattern = r.nextInt(3) == 0 ? r.nextInt(PATTERN.length) : 0;
      stale = true;
      rebuildWidgets();
   }

   private void print() {
      if (name.isBlank()) {
         String[] first = {"Cobalt", "Ember", "Halo", "Rook", "Vesper", "Onyx", "Falcon", "Quill", "Drift", "Sable", "Comet", "Thorn"};
         var r = java.util.concurrent.ThreadLocalRandom.current();
         name = first[r.nextInt(first.length)] + " " + r.nextInt(2, 100);
      }
      JsonObject o = new JsonObject();
      o.addProperty("op", "suit");
      o.addProperty("name", "");
      o.add("spec", spec());
      o.addProperty("machine", true);
      ForgeClient.ask(0, o);
      onClose();
   }

   private void mixed() {
      COLOURS[paint] = Mth.hsvToRgb(Math.min(0.999F, hue), sat, val) & 0xFFFFFF;
   }

   private boolean pick(double mx, double my, boolean first) {
      if (mx >= x + 8 && mx < x + 126) {
         if (first && my >= y + 100 && my < y + 114) {
            paint = Mth.clamp((int)((mx - x - 8) / 23.6), 0, 4);
            int c = COLOURS[paint];
            float[] h = java.awt.Color.RGBtoHSB(c >> 16 & 255, c >> 8 & 255, c & 255, null);
            hue = h[0];
            sat = h[1];
            val = h[2];
            return true;
         }
         if (first && my >= y + 117 && my < y + 133) {
            COLOURS[paint] = INK[Mth.clamp((int)((mx - x - 8) / 14.75), 0, 7) + (my >= y + 125 ? 8 : 0)];
            stale = true;
            return true;
         }
         if (my >= y + 135 && my < y + 156) {
            float k = Mth.clamp((float)(mx - x - 8) / 117, 0, 1);
            if (my < y + 142) {
               hue = k;
            } else if (my < y + 149) {
               sat = k;
            } else {
               val = k;
            }
            mixed();
            return true;
         }
      }
      return false;
   }

   @Override
   public boolean mouseClicked(double mx, double my, int button) {
      return pick(mx, my, true) || super.mouseClicked(mx, my, button);
   }

   @Override
   public boolean mouseDragged(double mx, double my, int button, double dx, double dy) {
      if (mx > x + 132 && mx < x + 262 && my < y + 180) {
         turn += (float)dx * 0.02F;
         spinning = false;
         return true;
      }
      return pick(mx, my, false) || super.mouseDragged(mx, my, button, dx, dy);
   }

   @Override
   public boolean mouseReleased(double mx, double my, int button) {
      stale = true;                                 // the preview is repainted once a colour is settled
      return super.mouseReleased(mx, my, button);
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      super.renderBackground(g, mx, my, partial);
      int glow = 0xFF000000 | COLOURS[4];
      float time = (System.currentTimeMillis() % 1000000) / 50F;
      Ink.quad(g, x, y, 0xF00B111B, x + WIDE, y, 0xF00B111B, x + WIDE, y + TALL, 0xF0060A11, x, y + TALL, 0xF0060A11);
      Ink.line(g, x, y, x + WIDE, y, 1.4F, glow);
      Ink.line(g, x, y + TALL, x + WIDE, y + TALL, 1.4F, glow);
      Ink.text(g, "DESIGN BENCH", x + 8, y + 7, 1.1F, 0xFFFFFFFF);
      Ink.text(g, "BODY", x + 8, y + 23, 0.7F, glow);
      for (int i = 0; i < 4; i++) {
         Ink.quad(g, x + 21, y + 32 + i * 16, 0x30FFFFFF, x + 113, y + 32 + i * 16, 0x30FFFFFF, x + 113, y + 46 + i * 16, 0x14FFFFFF, x + 21, y + 46 + i * 16, 0x14FFFFFF);
         Ink.text(g, PIECE[i], x + 24, y + 37 + i * 16, 0.65F, 0xFF8FA3B5);
         Ink.right(g, PARTS[i].displayName.replaceFirst("^SF-\\w+ ", ""), x + 110, y + 35.5F + i * 16, 0.9F, 0xFFFFFFFF);
      }
      for (int i = 0; i < 5; i++) {
         float a = x + 8 + i * 23.6F;
         int c = 0xFF000000 | COLOURS[i];
         if (i == paint) {
            g.fill((int)a - 1, y + 99, (int)a + 23, y + 115, 0xFFFFFFFF);
         }
         g.fill((int)a, y + 100, (int)a + 22, y + 114, c);
      }
      for (int i = 0; i < 16; i++) {
         float a = x + 8 + i % 8 * 14.75F;
         g.fill((int)a, y + 117 + i / 8 * 8, (int)a + 14, y + 124 + i / 8 * 8, 0xFF000000 | INK[i]);
      }
      for (int i = 0; i < 39; i++) {
         float k = i / 39F;
         int a = x + 8 + i * 3;
         g.fill(a, y + 135, a + 3, y + 141, 0xFF000000 | Mth.hsvToRgb(k, 0.9F, 1));
         g.fill(a, y + 142, a + 3, y + 148, 0xFF000000 | Mth.hsvToRgb(Math.min(0.999F, hue), k, Math.max(0.3F, val)));
         g.fill(a, y + 149, a + 3, y + 155, 0xFF000000 | Mth.hsvToRgb(Math.min(0.999F, hue), sat, k));
      }
      float[] now = {hue, sat, val};
      for (int i = 0; i < 3; i++) {
         int a = x + 8 + (int)(now[i] * 116);
         g.fill(a, y + 134 + i * 7, a + 1, y + 142 + i * 7, 0xFFFFFFFF);
      }
      Ink.text(g, "NUMBERS", x + 268, y + 12, 0.7F, glow);
      Ink.text(g, "WEAPONS", x + 268, y + 116, 0.7F, glow);
      Ink.text(g, "POWERS", x + 268, y + 126 + (Weapon.values().length) / 2 * 11, 0.7F, glow);
      if (!said.isEmpty()) {
         Ink.centre(g, said, x + 197, y + 8, 0.9F, 0xFFFFC46A);
      }
      // the stand
      float cx = x + 197, foot = y + 176;
      g.pose().pushPose();
      g.pose().translate(cx, foot, 0);
      g.pose().scale(1, 0.32F, 1);
      Ink.band(g, 0, 0, 0, 44, 0, 1, 0x50000000 | COLOURS[4], 0x00000000 | COLOURS[4], 1, 1);
      Ink.glow(g, 0, 0, 40, 1.6F, time * 0.004F, 0.75F, glow, 4);
      Ink.arc(g, 0, 0, 48, 1, -time * 0.006F, 0.4F, Ink.fade(glow, 0.6F));
      g.pose().popPose();
      preview(g, cx, foot);
   }

   private void preview(GuiGraphics g, float cx, float foot) {
      if (stale || trial == null) {
         stale = false;
         trial = new Blueprint(spec());
      }
      if (spinning) {
         turn = (System.currentTimeMillis() % 12000) / 12000F * Mth.TWO_PI;
      }
      g.flush();
      Lighting.setupForEntityInInventory();
      PoseStack pose = g.pose();
      pose.pushPose();
      pose.translate(cx, foot - 124, 200);
      pose.scale(82, 82, -82);
      pose.mulPose(Axis.XP.rotationDegrees(-8));
      pose.mulPose(Axis.YP.rotation(turn));
      for (int i = 0; i < 4; i++) {
         SuitModel m = SuitRender.model(PARTS[i], SLOTS[i], minecraft.player);
         Dress.stand(m, SLOTS[i]);
         m.renderToBuffer(pose, g.bufferSource().getBuffer(RenderType.entityCutoutNoCull(Skins.trial(trial, PARTS[i], false))), 15728880, OverlayTexture.NO_OVERLAY);
         m.renderToBuffer(pose, g.bufferSource().getBuffer(SuitTypes.glow(Skins.trial(trial, PARTS[i], true))), 15728880, OverlayTexture.NO_OVERLAY);
      }
      pose.popPose();
      g.flush();
      Lighting.setupFor3DItems();
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }

   /** A number from its least to its most, dragged or clicked. */
   private static final class Bar extends AbstractWidget {
      private final String stat;

      Bar(int x, int y, int w, String stat) {
         super(x, y, w, 9, Component.literal(stat));
         this.stat = stat;
      }

      private void set(double mx) {
         int low = start(stat) == 0 ? 0 : 1, top = most(stat);
         NUMBERS.put(stat, Mth.clamp((int)Math.round((mx - getX() - 48) / (width - 62) * top), low, top));
      }

      @Override
      public void onClick(double mx, double my) {
         set(mx);
      }

      @Override
      protected void onDrag(double mx, double my, double dx, double dy) {
         set(mx);
      }

      @Override
      protected void renderWidget(GuiGraphics g, int mx, int my, float partial) {
         int v = NUMBERS.getOrDefault(stat, start(stat)), top = most(stat), glow = 0xFF000000 | COLOURS[4];
         Ink.text(g, Character.toUpperCase(stat.charAt(0)) + stat.substring(1), getX(), getY() + 1.5F, 0.75F, 0xFFC9D6E2);
         float a = getX() + 48, w = width - 62, y = getY() + 4.5F;
         Ink.line(g, a, y, a + w, y, 3, 0x40FFFFFF);
         Ink.line(g, a, y, a + w * v / top, y, 3, glow);
         Ink.band(g, a + w * v / top, y, 0, isHovered() ? 4 : 3.2F, 0, 1, 0xFFFFFFFF, 0xFFFFFFFF, 1, 1);
         Ink.right(g, String.valueOf(v), getX() + width, getY() + 1.5F, 0.75F, 0xFFFFFFFF);
      }

      @Override
      protected void updateWidgetNarration(net.minecraft.client.gui.narration.NarrationElementOutput out) {
         defaultButtonNarrationText(out);
      }
   }

   private static final class Chip extends AbstractWidget {
      private final java.util.function.BooleanSupplier on;
      private final Runnable flip;

      Chip(int x, int y, String text, java.util.function.BooleanSupplier on, Runnable flip) {
         super(x, y, 63, 10, Component.literal(text));
         this.on = on;
         this.flip = flip;
      }

      @Override
      public void onClick(double mx, double my) {
         flip.run();
      }

      @Override
      protected void renderWidget(GuiGraphics g, int mx, int my, float partial) {
         boolean lit = on.getAsBoolean();
         int glow = 0xFF000000 | COLOURS[4];
         g.fill(getX(), getY(), getX() + width, getY() + 10, lit ? Ink.fade(glow, 0.45F) : isHovered() ? 0x40FFFFFF : 0x22FFFFFF);
         g.fill(getX(), getY(), getX() + 2, getY() + 10, lit ? glow : 0x50FFFFFF);
         Ink.text(g, getMessage().getString(), getX() + 5, getY() + 2, 0.75F, lit ? 0xFFFFFFFF : 0xFFA9B7C4);
      }

      @Override
      protected void updateWidgetNarration(net.minecraft.client.gui.narration.NarrationElementOutput out) {
         defaultButtonNarrationText(out);
      }
   }
}
