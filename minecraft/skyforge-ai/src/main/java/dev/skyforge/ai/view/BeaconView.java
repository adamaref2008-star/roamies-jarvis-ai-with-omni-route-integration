package dev.skyforge.ai.view;

import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.net.Action;
import dev.skyforge.suit.Suit;
import java.util.List;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;

/** The suits that wait for a call, in the same glass as every other screen of the mod. */
public final class BeaconView extends Screen {
   private static final int WIDE = 250, SHOWN = 8;
   private int x, y, tall, first;
   private List<String> seen = List.of();

   public BeaconView() {
      super(Component.literal("Suit Beacon"));
   }

   @Override
   protected void init() {
      seen = List.copyOf(ClientState.status.hangar());
      int rows = Math.max(1, Math.min(SHOWN, seen.size()));
      tall = 46 + rows * 20;
      x = (width - WIDE) / 2;
      y = (height - tall) / 2;
      first = Math.max(0, Math.min(first, seen.size() - SHOWN));
      for (int i = first; i < Math.min(seen.size(), first + SHOWN); i++) {
         Suit s = Suit.byId(seen.get(i));
         if (s != null) {
            int index = i;
            addRenderableWidget(Sleek.of(s.displayName, x + 10, y + 24 + (i - first) * 20, WIDE - 24, 17, b -> {
               FlightController.send(Action.DEPLOY, index);
               onClose();
            }).left());
         }
      }
   }

   @Override
   public void tick() {
      if (!seen.equals(ClientState.status.hangar())) {
         rebuildWidgets();
      }
   }

   @Override
   public boolean mouseScrolled(double mx, double my, double dx, double dy) {
      first -= (int)Math.signum(dy);
      rebuildWidgets();
      return true;
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      super.renderBackground(g, mx, my, partial);
      Sleek.panel(g, x, y, WIDE, tall, 0x56C8E8);
      g.drawString(font, "SUIT BEACON", x + 10, y + 7, 0xFF8CE6FF, false);
      if (seen.isEmpty()) {
         g.drawString(font, "No suit is stored.", x + 10, y + 29, 0xFFC4D3DF, false);
      }
      g.drawString(font, seen.isEmpty() ? "Sneak + use it to store the one you wear." : "Pick one and it flies to you.", x + 10, y + tall - 14, 0xFF8496A6, false);
      Sleek.scroll(g, x + WIDE - 8, y + 24, tall - 46, first, SHOWN, seen.size());
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
