package dev.skyforge.ai.view;

import dev.skyforge.client.ClientState;
import dev.skyforge.client.ClientSetup;
import dev.skyforge.power.CoreItem;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.EquipmentSlot;

/** What you see of your suit without its helmet on: a small card over the hotbar with the core and, for loose jets, which of the four you wear. */
public final class SmallHud {
   private static final int LIVE = 0xFF6FE3FF, LOW = 0xFFFF5A4A, INK = 0xFFEAF4FA, SOFT = 0xFF8FA4B5;
   private static float shown;

   private SmallHud() {
   }

   /** True when it has drawn, or there is nothing to draw: then the old one isn't wanted. */
   public static boolean draw(GuiGraphics g) {
      Minecraft mc = Minecraft.getInstance();
      LocalPlayer p = mc.player;
      Suit suit = p == null ? null : SuitHelper.active(p);
      if (suit == null || mc.options.hideGui || SuitHelper.worn(p, EquipmentSlot.HEAD) != null && SuitHelper.powered(p) || ClientState.status.frost() > 5) {
         return false;
      }
      boolean rig = suit == Suit.RIG, live = SuitHelper.powered(p);
      // beside the hotbar and the off hand, where nothing else of the game's is; only the warning goes over the hearts
      int w = live ? Math.min(100, g.guiWidth() / 2 - 126) : 132, x = live ? 4 : g.guiWidth() / 2 - 91, y = g.guiHeight() - (live ? 22 : 74);
      if (w < 60) {
         return false;
      }
      g.fillGradient(x + 1, y, x + w - 1, y + 19, 0xB0101A26, 0xB0070C14);
      g.fillGradient(x, y + 1, x + 1, y + 18, 0xB0101A26, 0xB0070C14);
      g.fillGradient(x + w - 1, y + 1, x + w, y + 18, 0xB0101A26, 0xB0070C14);
      if (!live) {
         boolean none = SuitHelper.core(p) == 0;
         g.fill(x, y + 1, x + 2, y + 18, LOW);
         Ink.text(g, none ? "No power core" : "Core too weak", x + 7, y + 3, 0.75F, LOW);
         Ink.text(g, rig ? "Put any core in your Heart slot" : "Needs a " + CoreItem.ofTier(suit.coreTier()).getHoverName().getString() + ", press " + ClientSetup.keyLabel("core"), x + 7, y + 11, 0.6F, INK);
         return true;
      }
      float power = Mth.clamp(ClientState.status.energy() / (float)Math.max(1, ClientState.status.capacity()), 0, 1);
      shown += (power - shown) * 0.15F;
      int c = power < 0.15F ? LOW : LIVE;
      g.fill(x, y + 1, x + 2, y + 18, c);
      Ink.text(g, rig ? "JETS" : suit.displayName.toUpperCase(java.util.Locale.ROOT), x + 7, y + 3, 0.6F, SOFT);
      Ink.right(g, Math.round(power * 100) + "%", x + w - (rig ? 30 : 6), y + 2, 0.8F, c == LOW ? LOW : INK);
      float end = x + w - (rig ? 30 : 6), from = x + 7;
      g.fill((int)from, y + 12, (int)end, y + 15, 0x40FFFFFF);
      g.fillGradient((int)from, y + 12, (int)(from + (end - from) * shown), y + 15, c, Ink.fade(c, 0.6F));
      if (rig) {                                   // a little figure: two hands, two feet
         int hands = SuitHelper.sides(p, EquipmentSlot.CHEST), feet = SuitHelper.sides(p, EquipmentSlot.FEET), fx = x + w - 20, body = 0x60B8C8D4;
         g.fill(fx + 5, y + 2, fx + 8, y + 5, body);
         g.fill(fx + 4, y + 6, fx + 9, y + 11, body);
         g.fill(fx + 1, y + 7, fx + 3, y + 12, (hands & 2) != 0 ? LIVE : 0x50FF5A4A);
         g.fill(fx + 10, y + 7, fx + 12, y + 12, (hands & 1) != 0 ? LIVE : 0x50FF5A4A);
         g.fill(fx + 4, y + 12, fx + 6, y + 17, (feet & 2) != 0 ? LIVE : 0x50FF5A4A);
         g.fill(fx + 7, y + 12, fx + 9, y + 17, (feet & 1) != 0 ? LIVE : 0x50FF5A4A);
      }
      return true;
   }
}
