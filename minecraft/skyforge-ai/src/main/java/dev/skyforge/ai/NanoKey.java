package dev.skyforge.ai;

import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.client.FlightController;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.net.Action;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.KeyMapping;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.world.entity.EquipmentSlot;

/** One key for the nano suit: a tap puts it on or changes the weapon, holding it folds the suit back into the reactor. */
public final class NanoKey {
   private static final int LONG = 14, SHORT = 7;
   private static KeyMapping key;
   private static int held;
   private static boolean spent;

   private NanoKey() {
   }

   /** Runs before Skyforge looks at the key, and takes the presses it would have seen. */
   public static void tick(Minecraft mc) {
      LocalPlayer p = mc.player;
      if (p == null) {
         held = 0;
         return;
      }
      if (key == null) {
         for (KeyMapping k : mc.options.keyMappings) {
            if (k.getName().equals("key.skyforge.form")) {
               key = k;
            }
         }
         if (key == null) {
            return;
         }
      }
      boolean pressed = false;
      while (key.consumeClick()) {
         pressed = true;
      }
      Suit worn = SuitHelper.worn(p, EquipmentSlot.CHEST);
      boolean nano = worn != null && worn.nano(), down = key.isDown() && mc.screen == null;
      if (pressed) {
         spent = false;
         if (!nano || p.isShiftKeyDown() && !FlightController.flying(p)) {
            spent = true;
            if (nano || p.getItemBySlot(EquipmentSlot.CHEST).getItem() instanceof NovaSeedItem) {
               FlightController.send(Action.NANO);
            } else if (SuitHelper.active(p) == null || dev.skyforge.ai.heart.Jets.only(p)) {
               if (p.isShiftKeyDown()) {
                  dev.skyforge.ai.heart.HeartClient.remote(true);
               } else {
                  dev.skyforge.ai.heart.HeartClient.call();
               }
            }
         } else if (!down) {                       // down and up again within one tick
            next(p);
            spent = true;
         }
         held = 0;
      }
      if (!down) {
         if (held > 0 && held < SHORT && !spent && nano) {
            next(p);
         }
         held = 0;
         spent = false;
         return;
      }
      if (spent || !nano) {
         return;
      }
      if (++held >= LONG) {
         spent = true;
         held = 0;
         FlightController.send(Action.NANO);
      }
   }

   /** The next thing the arm can turn into, or after the last one the plain blaster. */
   private static void next(LocalPlayer p) {
      if (!dev.skyforge.ai.forge.ForgeClient.ready() || !SuitHelper.powered(p)) {
         return;
      }
      Gun out = Guns.of(p), then = !out.form() ? Gun.values()[Gun.OWN] : out.ordinal() + 1 < Gun.values().length ? Gun.values()[out.ordinal() + 1] : Guns.base(p);
      dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "cycle:0");
      p.displayClientMessage(Component.literal(then.label), true);
   }

   /** Four short strokes closing in under the crosshair while the key is held. */
   public static void draw(GuiGraphics g, DeltaTracker delta) {
      int off = dev.skyforge.ai.heart.HeartClient.held();
      boolean out = off > 1;
      if (!out && (held < 3 || spent)) {
         return;
      }
      Minecraft mc = Minecraft.getInstance();
      float part = delta.getGameTimeDeltaPartialTick(false), t = Math.min(1, out ? (off - 1 + part) / (dev.skyforge.ai.heart.HeartClient.LONG - 1) : (held - 3 + part) / (LONG - 3));
      int x = g.guiWidth() / 2, y = g.guiHeight() / 2 + 18, wide = 34, done = Math.round(wide * t);
      g.fill(x - wide, y, x + wide, y + 2, 0x50102040);
      g.fill(x - wide, y, x - wide + done, y + 2, 0xFF9FD4FF);
      g.fill(x + wide - done, y, x + wide, y + 2, 0xFF9FD4FF);
      Component text = Component.literal(FlightController.flying(mc.player) ? "Landing first" : dev.skyforge.suit.SuitHelper.active(mc.player) instanceof Suit worn && worn.nano() ? "Folding away" : "Opening up");
      g.drawString(mc.font, text, x - mc.font.width(text) / 2, y + 6, 0xFFD8ECFF, true);
   }
}
