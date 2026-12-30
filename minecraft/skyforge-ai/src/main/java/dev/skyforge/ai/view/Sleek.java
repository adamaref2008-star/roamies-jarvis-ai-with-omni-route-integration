package dev.skyforge.ai.view;

import java.util.function.BooleanSupplier;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.Button;
import net.minecraft.client.gui.components.EditBox;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;

/** The look all of the suit's own screens share: glass panels, flat buttons that light up, plain entry lines. */
public class Sleek extends Button {
   /** The colour of the screen that is open. */
   public static int tint = 0xFF63D8FF;
   private boolean strong, left;
   private BooleanSupplier on = () -> false;
   private float lit;
   private long last;

   private Sleek(int x, int y, int w, int h, String text, OnPress go) {
      super(x, y, w, h, Component.literal(text), go, DEFAULT_NARRATION);
   }

   public static Sleek of(String text, int x, int y, int w, int h, OnPress go) {
      return new Sleek(x, y, w, h, text, go);
   }

   /** The one button the screen is about. */
   public Sleek strong() {
      strong = true;
      return this;
   }

   /** For tabs and list rows: which one is chosen. */
   public Sleek on(BooleanSupplier chosen) {
      on = chosen;
      return this;
   }

   public Sleek left() {
      left = true;
      return this;
   }

   @Override
   protected void renderWidget(GuiGraphics g, int mx, int my, float partial) {
      long now = System.currentTimeMillis();
      float want = active && isHoveredOrFocused() ? 1 : 0, step = Math.min(1, (now - last) / 120F);
      last = now;
      lit += (want - lit) * step;
      boolean chosen = on.getAsBoolean();
      int x = getX(), y = getY(), r = x + width, b = y + height, c = tint | 0xFF000000;
      int fill = !active ? 0x14FFFFFF : strong ? Ink.fade(c, 0.62F + 0.38F * lit) : chosen ? Ink.fade(c, 0.30F + 0.1F * lit) : mix(0x2A8FB4CC, Ink.fade(c, 0.34F), lit);
      int low = strong && active ? Ink.fade(c, 0.44F + 0.36F * lit) : Ink.fade(fill, 0.7F);
      // one pixel off each corner, so it reads as rounded
      g.fillGradient(x + 1, y, r - 1, b, fill, low);
      g.fillGradient(x, y + 1, x + 1, b - 1, fill, low);
      g.fillGradient(r - 1, y + 1, r, b - 1, fill, low);
      if (active && !strong) {
         g.fill(x + 1, b - 1, r - 1, b, Ink.fade(c, chosen ? 1 : 0.22F + 0.6F * lit));
         if (chosen && left) {
            g.fill(x, y + 1, x + 2, b - 1, c);
         }
      }
      var font = Minecraft.getInstance().font;
      String s = font.plainSubstrByWidth(getMessage().getString(), width - 6);
      int ink = !active ? 0xFF56616E : strong ? bright(c) ? 0xFF06121A : 0xFFFFFFFF : chosen || lit > 0.5F ? 0xFFFFFFFF : 0xFFC4D3DF;
      g.drawString(font, s, left ? x + 7 : x + (width - font.width(s) + 1) / 2, y + (height - 7) / 2, ink, false);
   }

   private static boolean bright(int c) {
      return (c >> 16 & 255) * 0.3F + (c >> 8 & 255) * 0.59F + (c & 255) * 0.11F > 150;
   }

   private static int mix(int a, int b, float k) {
      int out = 0;
      for (int s = 0; s < 32; s += 8) {
         out |= (int)Mth.lerp(k, a >>> s & 255, b >>> s & 255) << s;
      }
      return out;
   }

   /** A dark glass panel with a lit edge and bright corners. */
   public static void panel(GuiGraphics g, int x, int y, int w, int h, int tint) {
      int r = x + w, b = y + h, edge = Ink.fade(tint | 0xFF000000, 0.35F), c = tint | 0xFF000000;
      for (int i = 1; i <= 4; i++) {
         g.fill(x - i, y - i, r + i, b + i, 0x12000000);
      }
      g.fillGradient(x, y, r, b, 0xF2101824, 0xF2070B12);
      g.fillGradient(x + 1, y + 1, r - 1, y + 18, Ink.fade(c, 0.13F), tint & 0xFFFFFF);
      g.renderOutline(x, y, w, h, edge);
      for (int i = 0; i < 4; i++) {
         boolean e = i % 2 == 1, s = i > 1;
         int cx = e ? r - 10 : x, cy = s ? b - 1 : y;
         g.fill(cx, cy, cx + 10, cy + 1, c);
         g.fill(e ? r - 1 : x, s ? b - 10 : y, e ? r : x + 1, s ? b : y + 10, c);
      }
   }

   /** A thin bar beside a list that goes on; nothing when all of it shows. */
   public static void scroll(GuiGraphics g, int x, int y, int h, int first, int shown, int all) {
      if (all > shown) {
         int long_ = Math.max(12, h * shown / all), at = y + (h - long_) * first / (all - shown);
         g.fill(x, y, x + 2, y + h, 0x30FFFFFF);
         g.fill(x, at, x + 2, at + long_, tint | 0xFF000000);
      }
   }

   /** A line to type in, drawn by {@link #entry}. */
   public static EditBox box(int x, int y, int w, int h, String about) {
      EditBox e = new EditBox(Minecraft.getInstance().font, x + 5, y + (h - 8) / 2, w - 10, 9, Component.literal(about));
      e.setBordered(false);
      return e;
   }

   public static void entry(GuiGraphics g, EditBox e, int x, int y, int w, int h) {
      g.fill(x + 1, y, x + w - 1, y + h, 0x90000000);
      g.fill(x, y + 1, x + w, y + h - 1, 0x40000000);
      g.fill(x + 1, y + h - 1, x + w - 1, y + h, Ink.fade(tint | 0xFF000000, e.isFocused() ? 1 : 0.4F));
   }
}
