package dev.skyforge.ai.view;

import dev.skyforge.Config;
import dev.skyforge.ai.care.Care;
import dev.skyforge.ai.Link;
import dev.skyforge.ai.NanoPilot;
import dev.skyforge.ai.mixin.HudParts;
import dev.skyforge.ai.mixin.Scanning;
import dev.skyforge.ai.space.Climate;
import dev.skyforge.client.ClientSetup;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.client.Fx;
import dev.skyforge.client.Wren;
import dev.skyforge.compat.Space;
import dev.skyforge.net.StatusPayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.DeltaTracker;
import net.minecraft.client.Minecraft;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Monster;

/**
 * The view from inside the helmet: a dark shell round the edges, curved glass on both sides lit by thick white and
 * amber arcs, big numbers, a lit console along the bottom. The glass lags behind the head a little, so it has depth.
 */
public final class Visor {
   private static final int WHITE = 0xFFF2FAFF, AMBER = 0xFFFFA14A, RED = 0xFFFF4A3D, GREEN = 0xFF55F07A, ICE = 0xFFD5F2FF;
   private static final String[] COMPASS = {"N", "NE", "E", "SE", "S", "SW", "W", "NW"};
   /** The suit's own light, set afresh every frame. */
   private static int hue = 0x63D8FF, CYAN = 0xFF63D8FF, BLUE = 0xFF2F9BFF, DIM = 0xB063D8FF;
   private static float swayX, swayY, lastYaw, lastPitch, fast;
   private static double lastTime;

   private Visor() {
   }

   private static int tone(int alpha) {
      return alpha << 24 | hue;
   }


   /** When the display was last drawn; the chat moves up out of the way of it. */
   private static long drawn;

   public static boolean up() {
      return System.currentTimeMillis() - drawn < 200;
   }

   public static boolean draw(GuiGraphics g, DeltaTracker delta) {
      Minecraft mc = Minecraft.getInstance();
      LocalPlayer p = mc.player;
      Suit suit = p == null ? null : SuitHelper.active(p);
      if (suit == null || mc.options.hideGui || !Config.HUD.get() || !SuitHelper.powered(p) || SuitHelper.worn(p, EquipmentSlot.HEAD) == null) {
         return false;
      }
      if (mc.screen != null && !(mc.screen instanceof net.minecraft.client.gui.screens.ChatScreen)) {
         return true;                              // a menu is open; keep the view behind it clear
      }
      drawn = System.currentTimeMillis();
      StatusPayload s = ClientState.status;
      float partial = delta.getGameTimeDeltaPartialTick(false), time = p.tickCount + partial;
      int w = g.guiWidth(), h = g.guiHeight();
      hue = Look.colour(suit);
      CYAN = tone(255);
      DIM = tone(0xB0);
      BLUE = Look.OWN.get() ? CYAN : 0xFF2F9BFF;
      sway(p, partial, time);
      if (p.tickCount < HudParts.ai$bootedAt()) {
         HudParts.ai$bootedAt(p.tickCount - 100);   // a new world counts from nothing; the helmet was on already
      }
      float boot = Mth.clamp((time - HudParts.ai$bootedAt()) / 34F, 0, 1), on = boot * boot * (3 - 2 * boot);
      boolean inside = mc.options.getCameraType().isFirstPerson();

      if (inside && Config.HUD_FRAME.get()) {
         shell(g, w, h);
      }
      if (inside) {
         frost(g, w, h, s.frost(), time);
      }
      markers(g, mc, p, s, w, h, time);
      float broken = Look.BROKEN.get() ? Care.wear(p.getItemBySlot(EquipmentSlot.HEAD)) : 0;
      Glass.Fit fit = Glass.fit(broken, time);
      g.pose().pushPose();
      g.pose().translate(swayX + fit.x(), swayY + fit.y(), 0);
      if (Look.FLIGHT.get() && !fit.left()) {
         left(g, p, suit, s, h, time, on);
      }
      if (Look.CORE.get() && !fit.right()) {
         right(g, p, suit, s, w, h, time, on);
      }
      if (Look.RADAR.get()) {
         radar(g, p, 30, 27, 15, time, HudParts.ai$hostiles().stream().filter(e -> e instanceof Monster && e.isAlive()).count());
      }
      if (Look.COMPASS.get()) {
         top(g, p, w);
      }
      g.pose().popPose();
      g.pose().pushPose();
      g.pose().translate(swayX * 0.4F, swayY * 0.4F, 0);
      console(g, p, suit, s, w, h, time, on, inside);
      if (Look.BODY.get()) {
         Glass.body(g, p, 14, h - 56, WHITE, CYAN, DIM, AMBER, RED);
      }
      if (Look.PLACE.get()) {
         Ink.text(g, p.getBlockX() + "  " + p.getBlockY() + "  " + p.getBlockZ(), Look.BODY.get() ? 46 : 14, h - 14, 0.7F, CYAN);
      }
      g.pose().popPose();
      reticle(g, s, w, h, time);
      Glass.incoming(g, p, partial, w, h, RED);
      if (inside) {
         Glass.cracks(g, w, h, broken, time);
      }
      words(g, mc, p, s, w, h, boot);
      return true;
   }

   private static void sway(LocalPlayer p, float partial, float time) {
      float yaw = p.getViewYRot(partial), pitch = p.getViewXRot(partial);
      float dt = (float)Mth.clamp(time - lastTime, 0, 3);
      if (dt > 0) {
         float dy = Mth.clamp(Mth.wrapDegrees(yaw - lastYaw) / dt, -25, 25), dp = Mth.clamp((pitch - lastPitch) / dt, -25, 25), ease = 1 - (float)Math.pow(0.78, dt);
         swayX += (-dy * 0.7F - swayX) * ease;
         swayY += (-dp * 0.55F - swayY) * ease;
      }
      lastYaw = yaw;
      lastPitch = pitch;
      lastTime = time;
   }

   /** The dark inside of the helmet, thickest at the corners. */
   private static void shell(GuiGraphics g, int w, int h) {
      int dark = 0xD2020508, none = 0x00020508;
      float side = w * 0.17F, deep = h * 0.2F;
      Ink.quad(g, 0, 0, dark, 0, h, dark, side, h, none, side, 0, none);
      Ink.quad(g, w, 0, dark, w, h, dark, w - side, h, none, w - side, 0, none);
      Ink.quad(g, 0, 0, 0xB0020508, w, 0, 0xB0020508, w, deep * 0.55F, none, 0, deep * 0.55F, none);
      Ink.quad(g, 0, h, dark, w, h, dark, w, h - deep, none, 0, h - deep, none);
      for (int i = 0; i < 4; i++) {
         float cx = i % 2 == 0 ? 0 : w, cy = i < 2 ? 0 : h, dx = i % 2 == 0 ? 1 : -1, dy = i < 2 ? 1 : -1, r = h * 0.42F;
         Ink.quad(g, cx, cy, 0xC8020508, cx + dx * r, cy, none, cx + dx * r * 0.45F, cy + dy * r * 0.45F, none, cx, cy + dy * r, none);
      }
   }

   private static String number(double v) {
      return String.valueOf(Math.round(v));
   }

   /** The big glass on the left: how fast, how high, and what the jets are carrying. */
   private static void left(GuiGraphics g, LocalPlayer p, Suit suit, StatusPayload s, int h, float time, float on) {
      float cx = -h * 0.32F, cy = h * 0.47F, r = h * 0.76F, edge = 14;
      Ink.band(g, cx, cy, r * 0.42F, r - 4, -0.115F, 0.225F, 0xA0061422, 0x9A0A2034, 1, 1);
      Ink.glow(g, cx, cy, r, 3.2F, -0.12F, 0.235F * on, 0xFFFFF4E6, 5);
      Ink.glow(g, cx, cy, r + 6, 1.4F, -0.135F, 0.15F * on, AMBER, 3);
      Ink.arc(g, cx, cy, r + 11, 0.8F, -0.02F, 0.13F * on, DIM);
      float spin = time * 0.0012F;
      Ink.ticks(g, cx, cy, r - 9, 4, -0.11F + spin % 0.0125F, 0.2F, 16, tone(0x60), 0.7F);

      double speed = p.position().subtract(p.xo, p.yo, p.zo).length() * 20 * 3.6;
      fast += ((float)speed - fast) * 0.12F;
      float x = edge, y = h * 0.235F;
      Ink.text(g, "SPEED", x, y, 0.6F, CYAN);
      Ink.text(g, number(fast), x, y + 7, 2.1F, WHITE);
      Ink.text(g, "km/h", x + Ink.width(number(fast), 2.1F) + 3, y + 16, 0.6F, DIM);
      Ink.line(g, x, y + 26, x + 62, y + 26, 0.8F, DIM);
      boolean flying = FlightController.flying(p);
      Ink.text(g, "FLIGHT LOAD", x, y + 31, 0.95F, WHITE);
      Ink.text(g, !flying ? "On the ground" : dev.skyforge.ai.motion.Sonic.past(p) ? "SUPERSONIC, gear " + FlightController.gear() : FlightController.gear() > 0 ? "Boost, gear " + FlightController.gear() : speed < 6 ? "Holding hover" : "Cruising", x, y + 41, 0.6F, AMBER);
      // four little stacks: gear, heat, frost, plating
      float[] stack = {FlightController.gear() / 4F, s.heat() / 100, s.frost() / 100, Fx.integrity(p)};
      int[] tint = {AMBER, stack[1] > 0.75F ? RED : 0xFFFF7A4A, ICE, stack[3] < 0.25F ? RED : CYAN};
      String[] name = {"GEAR", "HEAT", "ICE", "PLATE"};
      for (int i = 0; i < 4; i++) {
         float bx = x + i * 17;
         for (int k = 0; k < 7; k++) {
            boolean lit = stack[i] * on * 7 > k + 0.02F;
            Ink.quad(g, bx, y + 73 - k * 3.4F, lit ? tint[i] : tone(0x30), bx + 11, y + 71 - k * 3.4F, lit ? tint[i] : tone(0x30),
               bx + 11, y + 73 - k * 3.4F, lit ? tint[i] : tone(0x30), bx, y + 75 - k * 3.4F, lit ? tint[i] : tone(0x30));
         }
         Ink.text(g, name[i], bx, y + 78, 0.5F, DIM);
      }
      Ink.text(g, "Altitude", x, y + 88, 0.6F, CYAN);
      Ink.text(g, number(p.getY()) + " m", x, y + 95, 1.3F, WHITE);
      float out = Climate.outside(p);
      Ink.text(g, "Outside", x + 48, y + 88, 0.6F, CYAN);
      Ink.text(g, Climate.words(out), x + 48, y + 96, 1.1F, out > Climate.HOT ? 0xFFFF8A4A : out < Climate.COLD ? ICE : WHITE);
      int toxin = dev.skyforge.ai.gear.Body.toxin;
      if (toxin > 0) {
         Ink.text(g, "Core toxin " + toxin + "%", x + 48, y + 109, 0.6F, toxin >= 75 ? RED : toxin >= 50 ? AMBER : DIM);
      }
      if (Space.sealed(p)) {
         Ink.text(g, "Sealed, air is good" + (Space.isOrbit(p.level()) ? " / in orbit" : ""), x, y + 109, 0.6F, GREEN);
      }
   }

   /** On the right: green status chips above, the core's dome below. */
   private static void right(GuiGraphics g, LocalPlayer p, Suit suit, StatusPayload s, int w, int h, float time, float on) {
      float power = s.energy() / Math.max(1, s.capacity());
      float cx = w + h * 0.02F, cy = h * 0.83F, r = h * 0.26F;
      Ink.band(g, cx, cy, r * 0.3F, r - 4, 0.5F, 0.25F, 0x90103A5A, 0x900A2032, 1, 1);
      Ink.glow(g, cx, cy, r, 2.6F, 0.485F, 0.27F * on, 0xFFFFF4E6, 5);
      Ink.arc(g, cx, cy, r - 9, 5, 0.5F, 0.25F, tone(0x30));
      Ink.arc(g, cx, cy, r - 9, 5, 0.5F, 0.25F * Mth.clamp(power, 0.001F, 1) * on, power < 0.15F ? RED : BLUE);
      Ink.arc(g, cx, cy, r - 17, 1.5F, 0.5F, 0.25F * on, DIM);
      Ink.ticks(g, cx, cy, r + 4, 4, 0.5F, 0.25F, 14, 0x90FFA14A, 0.8F);
      String pct = number(power * 100);
      Ink.right(g, pct, w - 11, h * 0.83F - 23, 1.35F, power < 0.15F ? RED : WHITE);
      Ink.text(g, "%", w - 9, h * 0.83F - 18.5F, 0.7F, DIM);
      Ink.right(g, "CORE", w - 5, h * 0.83F - 9, 0.6F, CYAN);

      float y = h * 0.2F, right = w - 12;
      List<String> chips = new ArrayList<>();
      chips.add(suit.displayName);
      if (SuitHelper.hasWeapons(p)) {
         chips.add(dev.skyforge.ai.arms.Guns.of(p) != dev.skyforge.ai.arms.Gun.PALM ? dev.skyforge.ai.arms.Guns.of(p).label : suit.weapons.get(s.weapon() % suit.weapons.size()).label);
      }
      if (dev.skyforge.ai.heart.RemoteState.on()) {
         chips.add(dev.skyforge.ai.heart.RemoteState.words(p));
      }
      if (NanoPilot.on()) {
         chips.add("Autopilot: " + NanoPilot.doing());
      }
      for (int i = 0; i < chips.size(); i++) {
         String text = chips.get(i);
         float wide = Ink.width(text, 0.9F) + 12, k = Math.min(1, on * 2 - i * 0.3F);
         int edge = i == 0 ? WHITE : i == 1 ? GREEN : AMBER;
         Ink.quad(g, right - wide, y, Ink.fade(0x500C2A1C, k), right, y, Ink.fade(0x900C2A2C, k), right, y + 12, Ink.fade(0x900C2A2C, k), right - wide, y + 12, Ink.fade(0x500C2A1C, k));
         Ink.line(g, right - wide, y + 12, right, y + 12, 1, Ink.fade(edge, k * 0.8F));
         Ink.right(g, text, right - 5, y + 2.5F, 0.9F, Ink.fade(edge, Math.max(0.05F, k)));
         y += 16;
      }
      if (suit.missiles > 0) {
         for (int i = 0; i < suit.missiles; i++) {
            float mx = right - 4 - i % 8 * 6, my = y + i / 8 * 9;
            int c = i < s.missiles() ? AMBER : 0x40FFA14A;
            Ink.quad(g, mx, my, c, mx + 3, my, c, mx + 3, my + 6.5F, c, mx, my + 6.5F, c);
         }
         Ink.right(g, "MISSILES " + s.missiles(), right, y + (suit.missiles > 8 ? 19 : 10), 0.55F, DIM);
      }
   }

   private static void radar(GuiGraphics g, LocalPlayer p, float cx, float cy, float r, float time, long threats) {
      Ink.band(g, cx, cy, 0, r, 0, 1, 0x900A2A44, 0xA00A1C2C, 1, 1);
      Ink.arc(g, cx, cy, r, 1, 0, 1, DIM);
      Ink.arc(g, cx, cy, r * 0.55F, 0.6F, 0, 1, tone(0x40));
      float turn = time * 0.012F;
      Ink.band(g, cx, cy, 0, r, turn, 0.14F, tone(0x50), tone(0x50), 0, 1);
      Ink.glow(g, cx, cy, r + 4, 1.6F, -turn * 0.4F, 0.3F, threats > 0 ? RED : AMBER, 2);
      Ink.arc(g, cx, cy, r + 4, 0.8F, -turn * 0.4F + 0.4F, 0.45F, DIM);
      for (Entity e : HudParts.ai$hostiles()) {
         double dx = e.getX() - p.getX(), dz = e.getZ() - p.getZ(), far = Math.hypot(dx, dz) / 32;
         if (far > 1 || !e.isAlive()) {
            continue;
         }
         double a = Math.atan2(dz, dx) - Math.toRadians(p.getYRot() + 180);
         float x = cx + (float)(Math.cos(a) * far * r), y = cy + (float)(Math.sin(a) * far * r);
         int c = e instanceof Monster ? RED : CYAN;
         Ink.quad(g, x - 1.2F, y, c, x, y - 1.2F, c, x + 1.2F, y, c, x, y + 1.2F, c);
      }
      Ink.quad(g, cx, cy - 2.6F, WHITE, cx + 1.8F, cy + 2, WHITE, cx, cy + 1, WHITE, cx - 1.8F, cy + 2, WHITE);
      if (threats > 0) {
         Ink.centre(g, threats + (threats == 1 ? " HOSTILE" : " HOSTILES"), cx, cy + r + 6, 0.55F, RED);
      }
   }

   private static void top(GuiGraphics g, LocalPlayer p, int w) {
      float heading = Mth.positiveModulo(p.getYRot() + 180, 360), cx = w / 2F;
      for (int deg = 0; deg < 360; deg += 5) {
         float off = Mth.wrapDegrees(deg - heading);
         if (Math.abs(off) > 50) {
            continue;
         }
         float x = cx + off * 2, y = 8 + off * off * 0.0034F, k = 1 - Math.abs(off) / 50;
         boolean major = deg % 45 == 0;
         Ink.line(g, x, y + 7, x, y + (major ? 13 : deg % 15 == 0 ? 11 : 9), 0.8F, Ink.fade(major ? WHITE : CYAN, k));
         if (major) {
            Ink.centre(g, COMPASS[deg / 45], x, y - 2, 0.8F, Ink.fade(WHITE, Math.max(0.1F, k)));
         }
      }
      Ink.quad(g, cx - 3, 24, AMBER, cx + 3, 24, AMBER, cx, 20.5F, AMBER, cx, 20.5F, AMBER);
   }

   /** The lit ledge along the bottom, rising towards the sides, with the keys on it. */
   private static void console(GuiGraphics g, LocalPlayer p, Suit suit, StatusPayload s, int w, int h, float time, float on, boolean inside) {
      int n = 40;
      for (int i = 0; inside && i < n; i++) {
         float a = i / (float)n * 2 - 1, b = (i + 1) / (float)n * 2 - 1;
         float x1 = w / 2F * (1 + a), x2 = w / 2F * (1 + b), y1 = h - 42 + bow(a), y2 = h - 42 + bow(b);
         Ink.quad(g, x1, y1, 0x90051423, x2, y2, 0x90051423, x2, y2 + 60, 0xD0020810, x1, y1 + 60, 0xD0020810);
         Ink.line(g, x1, y1, x2, y2, 1.1F, Ink.fade(0xFFBFE9FF, on * (0.35F + 0.65F * Math.abs(a))));
         Ink.quad(g, x1, y1 - 5, hue, x2, y2 - 5, hue, x2, y2, tone(0x4A), x1, y1, tone(0x4A));
         if (i % 2 == 0 && Math.abs(a) > 0.42F) {
            Ink.quad(g, x1 + 2, y1 + 4, 0x702F9BFF, x2 - 2, y2 + 4, 0x702F9BFF, x2 - 2, y2 + 6, 0x702F9BFF, x1 + 2, y1 + 6, 0x702F9BFF);
         }
      }
      float glint = (time * 0.006F) % 1 * 2 - 1;
      if (inside) {
         Ink.line(g, w / 2F * (1 + glint) - 14, h - 42 + bow(glint), w / 2F * (1 + glint) + 14, h - 42 + bow(glint), 1.6F, 0xA0FFFFFF);
      }
      if (!SuitHelper.hasWeapons(p) || !Look.KEYS.get()) {
         return;
      }
      float left = w / 2F + 98, x = left, y = h - 44;
      x = key(g, x, y, "fire", "FIRE", !s.overheated(), s.charge() > 0);
      if (suit.missiles > 0) {
         x = key(g, x, y, "missile", "MSL", s.missiles() > 0, false);
      }
      if (suit == Suit.COLOSSUS || suit.lance) {
         x = key(g, x, y, "lance", suit == Suit.COLOSSUS ? "SLAM" : "LANCE", s.energy() >= 500 && !s.overheated(), false);
      }
      y += 21;
      x = left;
      if (suit.nano()) {
         x = key(g, x, y, "form", "NANO", true, dev.skyforge.ai.arms.Guns.of(Minecraft.getInstance().player).form());
      }
      x = key(g, x, y, "lock", "LOCK", true, s.targetId() != -1);
      key(g, x, y, "scan", "SCAN", true, Scanning.ai$scanning());
      if (suit.nano()) {
         // one light per shape the nanites can take
         var out = dev.skyforge.ai.arms.Guns.of(Minecraft.getInstance().player);
         int count = 1 + dev.skyforge.ai.arms.Gun.FORMS, at = out.form() ? out.ordinal() - dev.skyforge.ai.arms.Gun.OWN + 1 : 0;
         for (int i = 0; i < count; i++) {
            float cx = w / 2F + (i - (count - 1) / 2F) * 15, cy = h - 86;
            boolean now = i == at;
            for (int k = 0; k < 6; k++) {
               Ink.arc(g, cx, cy, 4.6F, now ? 1.6F : 0.8F, k / 6F, 1 / 6F, now ? CYAN : DIM);
            }
            if (now) {
               Ink.band(g, cx, cy, 0, 3, 0, 1, WHITE, CYAN, 1, 1);
            }
         }
      }
   }

   private static float bow(float t) {
      return -Math.max(0, Math.abs(t) - 0.38F) * 26;
   }

   private static float key(GuiGraphics g, float x, float y, String key, String name, boolean ready, boolean active) {
      int edge = active ? AMBER : ready ? CYAN : 0xFF45525C;
      Ink.quad(g, x + 3, y, active ? 0x80704010 : 0x800A2032, x + 20, y, active ? 0x80704010 : 0x800A2032, x + 17, y + 19, 0xA0040A12, x, y + 19, 0xA0040A12);
      Ink.line(g, x + 3, y, x + 20, y, 1, edge);
      Ink.line(g, x, y + 19, x + 17, y + 19, 0.8F, Ink.fade(edge, 0.6F));
      Ink.centre(g, ClientSetup.keyLabel(key), x + 10, y + 3, 1, ready ? WHITE : 0xFF7A8890);
      Ink.centre(g, name, x + 9, y + 13, 0.5F, edge);
      return x + 21;
   }

   private static void reticle(GuiGraphics g, StatusPayload s, int w, int h, float time) {
      float cx = w / 2F, cy = h / 2F, spin = time * 0.004F;
      Ink.arc(g, cx, cy, 10, 0.7F, 0, 1, tone(0x60));
      Suit worn = SuitHelper.active(Minecraft.getInstance().player);
      if (worn == Suit.COLOSSUS || worn == Suit.ANVIL || worn == Suit.WARDEN) {      // the heavy ones aim through a gun sight
         for (int i = 0; i < 4; i++) {
            float sx = i % 2 == 0 ? -15 : 15, sy = i < 2 ? -15 : 15;
            Ink.line(g, cx + sx, cy + sy, cx + sx * 0.5F, cy + sy, 1.2F, CYAN);
            Ink.line(g, cx + sx, cy + sy, cx + sx, cy + sy * 0.5F, 1.2F, CYAN);
         }
      } else if (worn != null && worn.nano()) {                                      // the nano ones through a cell of the mesh
         for (int i = 0; i < 6; i++) {
            float a = (i / 6F + spin) * Mth.TWO_PI, b = a + Mth.TWO_PI / 7.5F;
            Ink.line(g, cx + Mth.cos(a) * 15, cy + Mth.sin(a) * 15, cx + Mth.cos(b) * 15, cy + Mth.sin(b) * 15, 1.1F, CYAN);
         }
      } else for (int i = 0; i < 3; i++) {
         Ink.arc(g, cx, cy, 14.5F, 1.1F, spin + i / 3F, 0.14F, CYAN);
         float a = (spin + i / 3F + 0.07F) * Mth.TWO_PI;
         Ink.line(g, cx + Mth.cos(a) * 5, cy + Mth.sin(a) * 5, cx + Mth.cos(a) * 9, cy + Mth.sin(a) * 9, 0.7F, 0xA0F2FAFF);
      }
      Ink.arc(g, cx, cy, 18, 1.6F, -spin * 1.6F, 0.2F, AMBER);
      if (s.charge() > 0 && !dev.skyforge.ai.arms.Guns.of(Minecraft.getInstance().player).steady()) {
         float k = Math.min(1, s.charge() / 30F);
         Ink.glow(g, cx, cy, 22, 2, -0.25F, k, k >= 1 ? AMBER : WHITE, 2);
         dev.skyforge.suit.Suit suit = dev.skyforge.suit.SuitHelper.active(Minecraft.getInstance().player);
         if (suit == null || suit.weapons.get(s.weapon() % suit.weapons.size()) != dev.skyforge.suit.Weapon.PULSE
            || dev.skyforge.ai.arms.Guns.of(Minecraft.getInstance().player) != dev.skyforge.ai.arms.Gun.PALM) {
            return;
         }
         for (int i = 1; i < 4; i++) {                          // where 75, 100 and 200 percent begin
            float a = (dev.skyforge.ai.motion.Charge.mark(i) - 0.25F) * Mth.TWO_PI;
            Ink.line(g, cx + Mth.cos(a) * 19, cy + Mth.sin(a) * 19, cx + Mth.cos(a) * 25, cy + Mth.sin(a) * 25, 1, k >= dev.skyforge.ai.motion.Charge.mark(i) ? AMBER : 0x80F2FAFF);
         }
         String percent = dev.skyforge.ai.motion.Charge.PERCENT[dev.skyforge.ai.motion.Charge.level(s.charge())] + "%";
         g.drawCenteredString(Minecraft.getInstance().font, percent, w / 2, h / 2 + 29, k >= 1 ? AMBER : WHITE);
      }
   }

   private static void markers(GuiGraphics g, Minecraft mc, LocalPlayer p, StatusPayload s, int w, int h, float time) {
      if (Config.HUD_MARKERS.get()) {
         for (Entity e : HudParts.ai$hostiles()) {
            if (e.getId() == s.targetId() || !e.isAlive()) {
               continue;
            }
            int[] at = HudParts.ai$project(mc, e.getBoundingBox().getCenter(), w, h);
            if (at == null) {
               continue;
            }
            int c = e instanceof Monster ? 0xD0FFA14A : tone(0xB0);
            for (int i = 0; i < 4; i++) {
               Ink.arc(g, at[0], at[1], 7, 1, i / 4F + 0.085F, 0.08F, c);
            }
            Ink.text(g, (Scanning.ai$scanning() ? e.getType().getDescription().getString() + "  " : "") + (int)p.distanceTo(e) + " m", at[0] + 10, at[1] - 2, 0.6F, c);
         }
      }
      if (s.targetId() == -1 || !(p.level().getEntity(s.targetId()) instanceof LivingEntity t)) {
         return;
      }
      int[] at = HudParts.ai$project(mc, t.getBoundingBox().getCenter(), w, h);
      if (at == null) {
         return;
      }
      float spin = time * 0.008F, x = at[0], y = at[1];
      for (int i = 0; i < 3; i++) {
         Ink.glow(g, x, y, 19, 1.4F, spin + i / 3F, 0.2F, RED, 2);
         Ink.arc(g, x, y, 14, 0.9F, -spin * 1.5F + i / 3F, 0.16F, AMBER);
      }
      Ink.line(g, x + 14, y - 14, x + 30, y - 28, 0.8F, RED);
      Ink.line(g, x + 30, y - 28, x + 112, y - 28, 0.8F, RED);
      Ink.quad(g, x + 32, y - 27, 0x90200A0A, x + 112, y - 27, 0x20200A0A, x + 112, y - 3, 0x20200A0A, x + 32, y - 3, 0x90200A0A);
      Ink.text(g, t.getDisplayName().getString(), x + 35, y - 24, 0.8F, WHITE);
      Ink.text(g, (int)p.distanceTo(t) + " m   " + Math.round(t.getHealth()) + " health", x + 35, y - 15, 0.6F, AMBER);
      Ink.line(g, x + 35, y - 7, x + 107, y - 7, 2, 0x50FF4A3D);
      Ink.line(g, x + 35, y - 7, x + 35 + 72 * Mth.clamp(t.getHealth() / t.getMaxHealth(), 0, 1), y - 7, 2, RED);
   }

   /** Ice growing in from the edges of the glass. */
   private static void frost(GuiGraphics g, int w, int h, float frost, float time) {
      if (frost < 6) {
         return;
      }
      float k = Math.min(1, (frost - 6) / 80), deep = h * (0.08F + 0.3F * k);
      int soft = Ink.fade(0xB0D5F2FF, 0.25F + 0.75F * k), none = 0x00D5F2FF;
      Ink.quad(g, 0, 0, soft, w, 0, soft, w, deep * 0.7F, none, 0, deep * 0.7F, none);
      Ink.quad(g, 0, 0, soft, 0, h, soft, deep * 0.8F, h, none, deep * 0.8F, 0, none);
      Ink.quad(g, w, 0, soft, w, h, soft, w - deep * 0.8F, h, none, w - deep * 0.8F, 0, none);
      // needles: always the same ones, longer as it gets colder
      java.util.Random r = new java.util.Random(77);
      int count = 26 + (int)(60 * k);
      for (int i = 0; i < count; i++) {
         float along = r.nextFloat(), size = (0.35F + r.nextFloat()) * deep * 0.95F, lean = r.nextFloat() - 0.5F;
         int edge = r.nextInt(4);
         float x = edge < 2 ? along * w : edge == 2 ? 0 : w, y = edge < 2 ? 0 : along * h * 0.8F;
         float dx = edge < 2 ? lean : edge == 2 ? 1 : -1, dy = edge < 2 ? 1 : lean;
         crystal(g, x, y, dx, dy, size, Ink.fade(0xD0F0FBFF, 0.35F + 0.65F * k));
      }
   }

   private static void crystal(GuiGraphics g, float x, float y, float dx, float dy, float size, int c) {
      float l = (float)Math.hypot(dx, dy);
      dx /= l;
      dy /= l;
      float ex = x + dx * size, ey = y + dy * size;
      Ink.quad(g, x - dy * 1.3F, y + dx * 1.3F, c, x + dy * 1.3F, y - dx * 1.3F, c, ex, ey, c & 0xFFFFFF, ex, ey, c & 0xFFFFFF);
      for (int i = 1; i < 4; i++) {
         float t = i * 0.22F, b = size * 0.26F * (1 - t), bx = x + dx * size * t, by = y + dy * size * t;
         for (int k = -1; k <= 1; k += 2) {
            Ink.line(g, bx, by, bx + (dx * 0.6F - dy * k * 0.8F) * b, by + (dy * 0.6F + dx * k * 0.8F) * b, 0.7F, Ink.fade(c, 1 - t));
         }
      }
   }

   private static void words(GuiGraphics g, Minecraft mc, LocalPlayer p, StatusPayload s, int w, int h, float boot) {
      if (boot < 1) {
         float y = h * boot;
         Ink.quad(g, 0, y - 18, hue, w, y - 18, hue, w, y, tone(0x50), 0, y, tone(0x50));
         Ink.centre(g, "SYSTEMS ONLINE", w / 2F, h / 2F - 40, 1, WHITE);
      }
      String said = Wren.text();
      if (said != null) {
         String who = Link.up() ? Link.name : "WREN";
         var lines = mc.font.split(Component.literal(said), Math.min(230, w / 2));
         float y = 34, half = 0;
         for (var l : lines) {
            half = Math.max(half, mc.font.width(l) / 2F);
         }
         half = Math.max(half, 24) + 12;
         float cx = w / 2F, high = 13 + lines.size() * 10;
         Ink.quad(g, cx - half, y, 0x00081A2A, cx, y, 0xA0081A2A, cx, y + high, 0xA0081A2A, cx - half, y + high, 0x00081A2A);
         Ink.quad(g, cx, y, 0xA0081A2A, cx + half, y, 0x00081A2A, cx + half, y + high, 0x00081A2A, cx, y + high, 0xA0081A2A);
         Ink.centre(g, who, cx, y + 2, 0.65F, AMBER);
         for (int i = 0; i < lines.size(); i++) {
            g.drawString(mc.font, lines.get(i), (int)(cx - mc.font.width(lines.get(i)) / 2F), (int)y + 10 + i * 10, WHITE);
         }
      }
      List<String> bad = new ArrayList<>();
      if (s.energy() / Math.max(1, s.capacity()) < 0.15F) {
         bad.add("POWER LOW");
      }
      if (s.overheated()) {
         bad.add("CORE TOO HOT");
      }
      if (s.iced()) {
         bad.add("THRUSTERS FROZEN");
      } else if (s.frost() > 55) {
         bad.add("ICE BUILDING UP");
      }
      if (Care.wear(p.getItemBySlot(EquipmentSlot.FEET)) > Care.FAILING) {
         bad.add("THRUSTERS DAMAGED");
      }
      if (Care.wear(p.getItemBySlot(EquipmentSlot.HEAD)) > Care.FAILING) {
         bad.add("HELMET BREACHED");
      }
      if (Fx.integrity(p) < 0.25F) {
         bad.add("PLATING FAILING");
      }
      if (p.getHealth() <= 6) {
         bad.add("YOU ARE HURT");
      }
      boolean flash = p.tickCount / 8 % 2 == 0;
      for (int i = 0; i < bad.size(); i++) {
         float y = h / 2F + 30 + i * 14, half = mc.font.width(bad.get(i)) / 2F + 10, cx = w / 2F;
         int c = flash ? RED : AMBER;
         Ink.quad(g, cx - half, y - 2, 0x80400A06, cx + half, y - 2, 0x80400A06, cx + half - 5, y + 10, 0x80400A06, cx - half + 5, y + 10, 0x80400A06);
         Ink.line(g, cx - half, y - 2, cx - half + 5, y + 10, 1.2F, c);
         Ink.line(g, cx + half, y - 2, cx + half - 5, y + 10, 1.2F, c);
         Ink.centre(g, bad.get(i), cx, y, 1, c);
      }
   }
}
