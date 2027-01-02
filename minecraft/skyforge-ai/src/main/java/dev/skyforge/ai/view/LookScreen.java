package dev.skyforge.ai.view;

import dev.skyforge.Config;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

/** Switches for the helmet display. Lit means shown. */
public final class LookScreen extends Screen {
   private static final int WIDE = 248, TALL = 212;
   private int x, y;

   public LookScreen() {
      super(Component.literal("Helmet display"));
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      addRenderableWidget(Sleek.of("Whole display", x + 8, y + 20, 114, 16, b -> flip(Config.HUD)).on(Config.HUD::get));
      addRenderableWidget(Sleek.of("Mark enemies", x + 126, y + 20, 114, 16, b -> flip(Config.HUD_MARKERS)).on(Config.HUD_MARKERS::get));
      int i = 2;
      for (var part : Look.PARTS.entrySet()) {
         addRenderableWidget(Sleek.of(part.getKey(), x + 8 + i % 2 * 118, y + 20 + i / 2 * 19, 114, 16, b -> flip(part.getValue())).on(part.getValue()::get));
         i++;
      }
      addRenderableWidget(Sleek.of("Update by itself", x + 126, y + 168, 114, 16, b -> flip(Look.UPDATES)).on(Look.UPDATES::get));
      addRenderableWidget(Sleek.of("Check now", x + 180, y + 188, 60, 16, b -> dev.skyforge.ai.Updater.now()));
      Look.Quality[] all = Look.Quality.values();
      for (int k = 0; k < all.length; k++) {
         Look.Quality q = all[k];
         addRenderableWidget(Sleek.of(q.label, x + 8 + k * 59, y + 150, 55, 16, b -> {
            Look.QUALITY.set(q);
            Look.SPEC.save();
         }).on(() -> Look.QUALITY.get() == q));
      }
   }

   private static void flip(net.neoforged.neoforge.common.ModConfigSpec.BooleanValue v) {
      v.set(!v.get());
      v.save();
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      Sleek.panel(g, x, y, WIDE, TALL, Sleek.tint);
      g.drawString(font, title, x + 9, y + 7, 0xFFF2FAFF, false);
      g.drawString(font, "Sparks and smoke", x + 9, y + 139, 0xFFB8D8E6, false);
      g.drawString(font, "Lit buttons are on", x + 9, y + 172, 0xFF7F9AA8, false);
      g.drawString(font, "Skyforge " + dev.skyforge.ai.Updater.version(), x + 9, y + 188, 0xFFB8D8E6, false);
      dev.skyforge.ai.view.Ink.text(g, font.plainSubstrByWidth(dev.skyforge.ai.Updater.state(), 220), x + 9, y + 198, 0.75F, 0xFF7F9AA8);
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
