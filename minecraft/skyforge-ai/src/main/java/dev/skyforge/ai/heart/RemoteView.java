package dev.skyforge.ai.heart;

import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.resources.ResourceLocation;
import net.minecraft.util.RandomSource;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.client.event.ClientPlayerNetworkEvent;
import net.neoforged.neoforge.client.event.ClientTickEvent;
import net.neoforged.neoforge.client.event.RegisterGuiLayersEvent;
import net.neoforged.neoforge.common.NeoForge;

/** The picture breaking up as the link opens or closes, and a thin frame round it for as long as it is open. */
final class RemoteView {
   private static final int LONG = 16;

   private RemoteView() {
   }

   static void start(IEventBus bus) {
      bus.addListener((RegisterGuiLayersEvent e) -> e.registerAboveAll(ResourceLocation.fromNamespaceAndPath("skyforge", "remote"), RemoteView::draw));
      NeoForge.EVENT_BUS.addListener((ClientTickEvent.Post e) -> RemoteState.since = Math.min(100, RemoteState.since + 1));
      NeoForge.EVENT_BUS.addListener((ClientPlayerNetworkEvent.LoggingOut e) -> RemoteState.clear());
   }

   private static void draw(GuiGraphics g, DeltaTracker delta) {
      int w = g.guiWidth(), h = g.guiHeight();
      float t = (RemoteState.since + delta.getGameTimeDeltaPartialTick(false)) / LONG;
      if (t < 1) {
         int dark = (int)(235 * (1 - t) * (1 - t));
         g.fill(0, 0, w, h, dark << 24 | 0x061018);
         RandomSource dice = RandomSource.create(RemoteState.since * 31L);
         for (int i = 0; i < 26 * (1 - t); i++) {
            int y = dice.nextInt(h), x = dice.nextInt(w), wide = 20 + dice.nextInt(w / 3), c = (int)((60 + dice.nextInt(120)) * (1 - t));
            g.fill(x - wide / 2, y, x + wide / 2, y + 1 + dice.nextInt(2), c << 24 | 0x9FD8FF);
         }
         int mid = (int)(h / 2F * Math.min(1, t * 2.4F));                       // the picture opens from a line in the middle
         g.fill(0, 0, w, h / 2 - mid, 0xFF04080C);
         g.fill(0, h / 2 + mid, w, h, 0xFF04080C);
         g.fill(0, h / 2 - mid, w, h / 2 - mid + 1, 0xA09FD8FF);
         g.fill(0, h / 2 + mid - 1, w, h / 2 + mid, 0xA09FD8FF);
      }
      if (RemoteState.on() && !Minecraft.getInstance().options.hideGui) {
         int c = 0x809FD8FF, l = 18, m = 5;
         for (int i = 0; i < 4; i++) {
            int x = i % 2 == 0 ? m : w - m, y = i < 2 ? m : h - m, sx = i % 2 == 0 ? 1 : -1, sy = i < 2 ? 1 : -1;
            g.fill(Math.min(x, x + l * sx), Math.min(y, y + sy), Math.max(x, x + l * sx), Math.max(y, y + sy), c);
            g.fill(Math.min(x, x + sx), Math.min(y, y + l * sy), Math.max(x, x + sx), Math.max(y, y + l * sy), c);
         }
      }
   }
}
