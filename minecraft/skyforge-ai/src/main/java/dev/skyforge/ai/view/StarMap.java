package dev.skyforge.ai.view;

import dev.skyforge.ai.Trip;
import dev.skyforge.ai.space.Climate;
import dev.skyforge.ai.space.Stars;
import dev.skyforge.ai.space.Voyage;
import dev.skyforge.compat.Space;
import java.util.Random;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;

/** The sky: pick a planet and the suit flies there by itself. */
public class StarMap extends Screen {
   private static final String[] NAMES = {"Mercury", "Venus", "Earth", "Moon", "Mars", "Glacio"};
   private static final int[] COLOURS = {0xA39A92, 0xE8B45E, 0x3F8CFF, 0xC9CED6, 0xE0633A, 0x8FE6F5};
   private static final float[] AWAY = {0.2F, 0.32F, 0.47F, 0.47F, 0.63F, 0.86F}, SIZE = {5, 8, 9, 3.5F, 7, 9}, START = {0.1F, 0.62F, 0.35F, 0.35F, 0.86F, 0.93F};
   private final long opened = System.currentTimeMillis();
   private String picked;
   private Button go;

   public StarMap() {
      super(Component.literal("Star map"));
   }

   @Override
   protected void init() {
      String now = Stars.world(minecraft.player.level());
      picked = picked == null ? now.equals("mars") ? "Earth" : "Mars" : picked;
      go = addRenderableWidget(Button.builder(Component.literal("Fly there"), b -> {
         Trip.start(minecraft.player, picked);
         onClose();
      }).bounds(width - 138, height - 44, 120, 20).build());
   }

   private float[] at(int i) {
      float time = (System.currentTimeMillis() - opened) / 1000F, cx = width * 0.335F, cy = height * 0.52F, reach = Math.min(width * 0.335F, height * 0.62F);
      if (i == 3) {
         float[] e = at(2);
         float a = time * 0.25F;
         return new float[]{e[0] + Mth.cos(a) * 21, e[1] + Mth.sin(a) * 13};
      }
      float a = (START[i] + time * 0.0035F / AWAY[i]) * Mth.TWO_PI;
      return new float[]{cx + Mth.cos(a) * reach * AWAY[i], cy + Mth.sin(a) * reach * AWAY[i] * 0.55F};
   }

   @Override
   public boolean mouseClicked(double mx, double my, int button) {
      int best = -1;
      double near = 18;
      for (int i = 0; i < NAMES.length; i++) {
         float[] p = at(i);
         double d = Math.hypot(mx - p[0], my - p[1]);
         if (d < near) {
            near = d;
            best = i;
         }
      }
      if (best >= 0) {
         picked = NAMES[best];
         return true;
      }
      return super.mouseClicked(mx, my, button);
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      g.fillGradient(0, 0, width, height, 0xFF030611, 0xFF070B1C);
      Random r = new Random(5);
      float time = (System.currentTimeMillis() - opened) / 1000F;
      for (int i = 0; i < 170; i++) {
         float x = r.nextFloat() * width, y = r.nextFloat() * height, k = 0.25F + 0.55F * Math.abs(Mth.sin(time * (0.3F + r.nextFloat()) + i));
         float s = 0.4F + r.nextFloat() * 0.5F;
         int c = Ink.fade(0xFFDCE9FF, k);
         Ink.quad(g, x, y - s, c, x + s, y, c, x, y + s, c, x - s, y, c);
      }
      float cx = width * 0.335F, cy = height * 0.52F, reach = Math.min(width * 0.335F, height * 0.62F);
      for (int i = 0; i < NAMES.length; i++) {
         if (i != 3) {
            g.pose().pushPose();
            g.pose().translate(cx, cy, 0);
            g.pose().scale(1, 0.55F, 1);
            Ink.arc(g, 0, 0, reach * AWAY[i], 0.9F, 0, 1, i == 5 ? 0x308FE6F5 : 0x4063D8FF);
            g.pose().popPose();
         }
      }
      Ink.band(g, cx, cy, 0, 11, 0, 1, 0xFFFFF6D8, 0xFFFFB040, 1, 1);
      Ink.band(g, cx, cy, 11, 30, 0, 1, 0x80FF9A30, 0x00FF9A30, 1, 1);
      String now = Stars.world(minecraft.player.level());
      for (int i = 0; i < NAMES.length; i++) {
         float[] p = at(i);
         int c = 0xFF000000 | COLOURS[i];
         float s = SIZE[i], light = (float)(Math.atan2(cy - p[1], cx - p[0]) / Mth.TWO_PI);
         Ink.band(g, p[0], p[1], s, s * 1.7F, 0, 1, 0x50000000 | COLOURS[i], COLOURS[i], 1, 1);
         Ink.band(g, p[0], p[1], 0, s, 0, 1, c, c, 1, 1);
         Ink.band(g, p[0], p[1], s * 0.25F, s, light + 0.27F, 0.46F, 0x30000008, 0xB0000008, 1, 1);
         if (NAMES[i].equals(picked)) {
            Ink.glow(g, p[0], p[1], s + 6, 1.3F, time * 0.15F, 0.7F, 0xFFFFA14A, 2);
         }
         if (NAMES[i].equalsIgnoreCase(now)) {
            Ink.arc(g, p[0], p[1], s + 3, 0.8F, 0, 1, 0xFF55F07A);
         }
         Ink.centre(g, NAMES[i], p[0], p[1] + s + (i == 3 ? 3 : 8), 0.7F, NAMES[i].equals(picked) ? 0xFFFFFFFF : 0xB0CFE6F5);
      }
      card(g, now);
   }

   private void card(GuiGraphics g, String now) {
      float x = width - 146, y = 34;
      Ink.quad(g, x, y, 0xA00A1828, width - 10, y, 0xA00A1828, width - 10, height - 16, 0xA0060C16, x, height - 16, 0xA0060C16);
      Ink.line(g, x, y, width - 10, y, 1.2F, 0xFFFFA14A);
      Ink.text(g, picked, x + 8, y + 8, 1.6F, 0xFFFFFFFF);
      float line = y + 28;
      float[] f = Stars.facts(picked.toLowerCase());
      Space.Destination d = Voyage.find(picked);
      if (f != null && d != null) {
         String[][] rows = {{"Outside", Climate.words(f[2])}, {"Gravity", Math.round(f[0] * 100) + "% of Earth"}, {"Air", f[1] > 0 ? "Can be breathed" : "None, stay sealed"},
            {"Suit range", "Level " + d.tier()}};
         for (String[] r : rows) {
            Ink.text(g, r[0], x + 8, line, 0.7F, 0xFF63D8FF);
            Ink.text(g, r[1], x + 8, line + 8, 0.95F, 0xFFE8F4FF);
            line += 22;
         }
      }
      String no = Voyage.refuse(minecraft.player, picked);
      go.active = no == null;
      String say = no != null ? no : Space.isOrbit(minecraft.player.level()) ? "The suit jumps there and lands. Jumping between planets takes 20% power."
         : "The suit climbs out of the sky, jumps and lands by itself. Any movement key takes back control.";
      int row = 0;
      for (var part : font.split(Component.literal(say), 162)) {
         if (row++ < 7) {
            g.pose().pushPose();
            g.pose().translate(x + 8, line + row * 8 - 6, 0);
            g.pose().scale(0.75F, 0.75F, 1);
            g.drawString(font, part, 0, 0, no != null ? 0xFFFFA14A : 0xFF9FB4C6);
            g.pose().popPose();
         }
      }
      Ink.text(g, "STAR MAP", 14, 12, 1.2F, 0xFFFFFFFF);
      Ink.text(g, now.isEmpty() ? "" : "You are " + (Space.isOrbit(minecraft.player.level()) ? "in orbit around " : "on ") + Character.toUpperCase(now.charAt(0)) + now.substring(1), 14, 25, 0.8F, 0xFF55F07A);
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
