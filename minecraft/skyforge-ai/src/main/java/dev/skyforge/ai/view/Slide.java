package dev.skyforge.ai.view;

import java.util.function.DoubleFunction;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.components.AbstractSliderButton;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.neoforged.neoforge.common.ModConfigSpec;

/** A setting that is dragged, in the look of {@link Sleek}. It is written down when it is let go. */
final class Slide extends AbstractSliderButton {
   private final String label;
   private final ModConfigSpec.DoubleValue setting;
   private final double least, most;
   private final DoubleFunction<String> say;

   Slide(String label, int x, int y, int w, ModConfigSpec.DoubleValue setting, double least, double most, DoubleFunction<String> say) {
      super(x, y, w, 16, Component.literal(label), Mth.clamp((setting.get() - least) / (most - least), 0, 1));
      this.label = label;
      this.setting = setting;
      this.least = least;
      this.most = most;
      this.say = say;
   }

   /** Close to the usual value it catches, so that it is easy to find again. */
   private double now() {
      double v = least + value * (most - least), usual = setting.getDefault();
      return Math.abs(v - usual) < (most - least) * 0.03 ? usual : v;
   }

   @Override
   protected void updateMessage() {
      setMessage(Component.literal(label + " " + say.apply(now())));
   }

   @Override
   protected void applyValue() {
      setting.set(now());
   }

   @Override
   public void onRelease(double x, double y) {
      super.onRelease(x, y);
      setting.save();
   }

   @Override
   public boolean keyPressed(int key, int scan, int mods) {
      boolean used = super.keyPressed(key, scan, mods);
      if (used) {
         setting.save();
      }
      return used;
   }

   @Override
   public void renderWidget(GuiGraphics g, int mx, int my, float partial) {
      int c = Sleek.tint | 0xFF000000, x = getX(), y = getY(), r = x + width, b = y + height, at = x + 2 + (int)Math.round(value * (width - 4));
      boolean lit = isHoveredOrFocused();
      var font = Minecraft.getInstance().font;
      g.fill(x, y, r, b, lit ? 0x38A8D0E8 : 0x248FB4CC);
      g.drawString(font, label, x + 4, y + 2, lit ? 0xFFFFFFFF : 0xFFC4D3DF, false);
      String v = say.apply(now());
      g.drawString(font, v, r - 4 - font.width(v), y + 2, c, false);
      g.fill(x + 2, b - 4, r - 2, b - 2, 0x50102030);
      g.fill(x + 2, b - 4, at, b - 2, Ink.fade(c, 0.8F));
      g.fill(at - 1, b - 5, at + 2, b - 1, 0xFFFFFFFF);
   }
}
