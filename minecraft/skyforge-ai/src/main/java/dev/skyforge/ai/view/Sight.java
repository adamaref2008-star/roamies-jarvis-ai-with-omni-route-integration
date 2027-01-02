package dev.skyforge.ai.view;

import dev.skyforge.ai.arms.Aim;
import dev.skyforge.ai.arms.Gun;
import dev.skyforge.ai.arms.Guns;
import dev.skyforge.ai.arms.Parts;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.decoration.ArmorStand;

/** The marker round the crosshair: what the blaster is about to hit, how far off it is, and how much life it has left. */
public final class Sight {
   private static LivingEntity on;
   private static float close, closeOld;
   private static int soon;
   private static boolean guided;

   private Sight() {
   }

   public static LivingEntity on() {
      return on;
   }

   public static void tick(Minecraft mc) {
      LocalPlayer p = mc.player;
      closeOld = close;
      Parts.Build b = SuitHelper.powered(p) ? Guns.build(p) : null;
      Gun g = b == null ? Gun.PALM : b.gun();
      if (b == null || g == Gun.PALM || g.edged() || b.has(Parts.SIGHTS)) {
         on = null;
      } else if (--soon <= 0 || on != null && !on.isAlive()) {
         soon = 4;
         guided = b.has(Parts.GUIDE);
         LivingEntity was = on;
         on = Aim.find(p, 64, guided ? Aim.CONE : 3.5, k -> !(k instanceof ArmorStand) && !k.isInvisible() && !(k instanceof net.minecraft.world.entity.OwnableEntity o && p.getUUID().equals(o.getOwnerUUID())));
         if (on != null && on != was) {
            close = closeOld = 0;
            p.playSound(dev.skyforge.registry.ModContent.LOCK.get(), 0.12F, 1.9F);
         }
      }
      close += ((on == null ? 0 : 1) - close) * 0.4F;
   }

   public static void draw(GuiGraphics g, DeltaTracker delta) {
      Minecraft mc = Minecraft.getInstance();
      if (mc.player == null || mc.options.hideGui || close < 0.03F || mc.screen != null) {
         return;
      }
      float k = Mth.lerp(delta.getGameTimeDeltaPartialTick(false), closeOld, close), cx = g.guiWidth() / 2F, cy = g.guiHeight() / 2F, r = 20 - 9 * k;
      int c = Ink.fade(guided ? 0xFFFF6A4A : 0xFF8FE4FF, k);
      for (int i = 0; i < 4; i++) {                                         // four corners that close in
         float x = i % 2 == 0 ? -1 : 1, y = i < 2 ? -1 : 1;
         Ink.line(g, cx + x * r, cy + y * r, cx + x * (r - 5), cy + y * r, 1.2F, c);
         Ink.line(g, cx + x * r, cy + y * r, cx + x * r, cy + y * (r - 5), 1.2F, c);
      }
      if (on != null && k > 0.5F) {
         float left = Mth.clamp(on.getHealth() / Math.max(1, on.getMaxHealth()), 0, 1);
         Ink.line(g, cx - 11, cy + r + 4, cx + 11, cy + r + 4, 1.4F, Ink.fade(0xFFFFFFFF, 0.25F * k));
         Ink.line(g, cx - 11, cy + r + 4, cx - 11 + 22 * left, cy + r + 4, 1.4F, c);
         Ink.centre(g, on.getName().getString() + "  " + Math.round(on.distanceTo(mc.player)) + " m", cx, cy + r + 8, 0.75F, c);
      }
   }
}
