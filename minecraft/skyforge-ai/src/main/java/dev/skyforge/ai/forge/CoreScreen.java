package dev.skyforge.ai.forge;

import com.google.gson.JsonObject;
import dev.skyforge.ai.view.Ink;
import dev.skyforge.ai.view.Sleek;
import dev.skyforge.client.SuitTypes;
import dev.skyforge.suit.Weapon;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.client.gui.GuiGraphics;
import net.minecraft.client.gui.screens.Screen;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;

/** The suit is printed: pick the core that goes in its chest, and what it fires. */
public class CoreScreen extends Screen {
   private static final int WIDE = 360, TALL = 212, ROWS = 8;
   static final Weapon[] FIRES = {Weapon.PULSE, Weapon.BEAM, Weapon.FLAME, Weapon.ROTARY};
   /** What a fire can be coloured: -1 is the suit's own. */
   private static final int[] TINTS = {-1, 0x3FA8FF, 0x4FF0FF, 0x5CFF7A, 0xFFD040, 0xFF8A2A, 0xFF3A30, 0xFF4FC8, 0xA468FF, 0xF4F8FF};
   /** What jets burn in when nobody picked a colour. */
   private static final int JET = 0xFF8A2A;
   private final boolean edit;
   private final int[] tints = new int[3];
   private final JsonObject given;
   private final List<JsonObject> cores = new ArrayList<>();
   private final int glow;
   private int x, y, first, picked;
   private Weapon one, two;

   CoreScreen(JsonObject o) {
      super(Component.literal("Pick a core"));
      given = o;
      edit = o.has("edit");
      tints[0] = o.has("first_colour") ? o.get("first_colour").getAsInt() : -1;
      tints[1] = o.has("second_colour") ? o.get("second_colour").getAsInt() : -1;
      tints[2] = o.has("flight_colour") ? o.get("flight_colour").getAsInt() : -1;
      glow = 0xFF000000 | o.get("glow").getAsInt();
      one = Weapon.valueOf(o.get("first").getAsString());
      two = Weapon.valueOf(o.get("second").getAsString());
      JsonObject own = new JsonObject();
      own.addProperty("id", "");
      own.addProperty("have", true);
      own.addProperty("special", false);
      cores.add(own);
      List<JsonObject> later = new ArrayList<>();
      o.getAsJsonArray("list").forEach(e -> (e.getAsJsonObject().get("have").getAsBoolean() ? cores : later).add(e.getAsJsonObject()));
      cores.addAll(later);
   }

   /** Only the fires of a suit that is made already. */
   static CoreScreen fires(dev.skyforge.suit.Suit suit) {
      Blueprint b = Forge.of(suit);
      JsonObject o = new JsonObject();
      o.addProperty("edit", true);
      o.addProperty("suit", b.name);
      o.addProperty("glow", b.glow);
      o.addProperty("tier", b.core);
      o.addProperty("first", suit.weapons.get(0).name());
      o.addProperty("second", suit.weapons.size() > 1 ? suit.weapons.get(1).name() : "NONE");
      o.addProperty("first_colour", b.fireOne);
      o.addProperty("second_colour", b.fireTwo);
      o.addProperty("flight_colour", b.flame);
      o.add("list", new com.google.gson.JsonArray());
      return new CoreScreen(o);
   }

   private int shade(int fire) {
      if (fire == 2) {
         return 0xFF000000 | (tints[2] >= 0 ? tints[2] : JET);
      }
      Weapon w = fire == 0 ? one : two;
      return 0xFF000000 | (tints[fire] >= 0 ? tints[fire] : w == Weapon.FLAME ? 0xFF8030 : w == Weapon.ROTARY ? 0xFFD070 : glow);
   }

   private CoreSpec spec(int i) {
      return Forge.cores().get(cores.get(i).get("id").getAsString());
   }

   private String name(int i) {
      CoreSpec c = spec(i);
      return c == null ? "Its own core" : c.name;
   }

   static Weapon next(Weapon now, int by, boolean none) {
      List<Weapon> all = new ArrayList<>(List.of(FIRES));
      if (none) {
         all.add(Weapon.NONE);
      }
      return all.get(Math.floorMod(all.indexOf(now) + by, all.size()));
   }

   /** The two are never the same: whichever was not touched makes way. */
   private void fire(boolean primary, int by) {
      if (primary) {
         one = next(one, by, false);
         two = two == one ? next(two, 1, true) : two;
      } else {
         two = next(two, by, true);
         two = two == one ? next(two, by, true) : two;
      }
      rebuildWidgets();
   }

   @Override
   protected void init() {
      x = (width - WIDE) / 2;
      y = (height - TALL) / 2;
      for (int i = first; !edit && i < Math.min(cores.size(), first + ROWS); i++) {
         int k = i;
         Sleek row = Sleek.of(name(i), x + 8, y + 30 + (i - first) * 20, 116, 18, b -> {
            picked = k;
            rebuildWidgets();
         }).left().on(() -> picked == k);
         addRenderableWidget(row);
      }
      for (int i = 0; i < 2; i++) {
         boolean primary = i == 0;
         int top = y + 42 + i * 50;
         addRenderableWidget(Sleek.of("<", x + 244, top, 16, 20, b -> fire(primary, -1)));
         addRenderableWidget(Sleek.of(">", x + 336, top, 16, 20, b -> fire(primary, 1)));
      }
      Sleek go = Sleek.of(edit ? "Save" : "Put it in", x + 244, y + TALL - 30, 108, 20, b -> {
         JsonObject o = new JsonObject();
         o.addProperty("op", edit ? "fires" : "seat");
         if (edit) {
            o.addProperty("name", given.get("suit").getAsString());
         } else {
            o.addProperty("at", given.get("at").getAsLong());
         }
         o.addProperty("core", cores.get(picked).get("id").getAsString());
         o.addProperty("first", one.name());
         o.addProperty("second", two.name());
         o.addProperty("first_colour", tints[0] < 0 ? "suit" : Spec.hex(tints[0]));
         o.addProperty("second_colour", tints[1] < 0 ? "suit" : Spec.hex(tints[1]));
         o.addProperty("flight_colour", tints[2] < 0 ? "suit" : Spec.hex(tints[2]));
         ForgeClient.ask(0, o);
         onClose();
      }).strong();
      go.active = cores.get(picked).get("have").getAsBoolean();
      addRenderableWidget(go);
   }

   private int swatches(int fire) {
      return fire == 2 ? y + 153 : y + 65 + fire * 50;
   }

   /** The swatch under the mouse: which fire times 100, plus which colour, or -1. */
   private int swatch(double mx, double my) {
      for (int i = 0; i < 3; i++) {
         int top = swatches(i);
         if (my >= top && my < top + 9 && mx >= x + 244 && mx < x + 352) {
            return i * 100 + Math.min(TINTS.length - 1, (int)((mx - x - 244) / 10.8));
         }
      }
      return -1;
   }

   @Override
   public boolean mouseClicked(double mx, double my, int button) {
      int k = swatch(mx, my);
      if (k >= 0) {
         tints[k / 100] = TINTS[k % 100];
         return true;
      }
      return super.mouseClicked(mx, my, button);
   }

   @Override
   public boolean mouseScrolled(double mx, double my, double sx, double sy) {
      first = Mth.clamp(first - (int)Math.signum(sy), 0, Math.max(0, cores.size() - ROWS));
      rebuildWidgets();
      return true;
   }

   @Override
   public void renderBackground(GuiGraphics g, int mx, int my, float partial) {
      super.renderBackground(g, mx, my, partial);
      CoreSpec c = spec(picked);
      int tint = 0xFF000000 | (c == null ? glow : c.colour);
      Sleek.tint = tint;
      Sleek.panel(g, x, y, WIDE, TALL, tint);
      g.drawString(font, font.plainSubstrByWidth(given.get("suit").getAsString().toUpperCase(java.util.Locale.ROOT) + (edit ? ": ITS FIRES" : ": PICK ITS CORE"), WIDE - 20), x + 8, y + 6, tint);
      if (!edit) {
         Sleek.scroll(g, x + 126, y + 30, ROWS * 20 - 2, first, ROWS, cores.size());
      }
   }

   @Override
   public void render(GuiGraphics g, int mx, int my, float partial) {
      super.render(g, mx, my, partial);
      CoreSpec c = spec(picked);
      JsonObject o = cores.get(picked);
      int tint = Sleek.tint;
      float time = (System.currentTimeMillis() % 1000000) / 50F, cx = x + 184, cy = y + 88;
      if (edit) {
         show(g, time);
      } else {
      Ink.band(g, cx, cy, 0, 50, 0, 1, 0x70000000 | Skins.mix(0, tint & 0xFFFFFF, 0.35F), 0x00000000, 1, 1);
      Ink.arc(g, cx, cy, 48, 1, time * 0.003F, 0.7F, Ink.fade(tint, 0.5F));
      Ink.ticks(g, cx, cy, 52, 3, -time * 0.002F, 1, 24, Ink.fade(tint, 0.4F), 1);
      g.flush();
      g.pose().pushPose();
      g.pose().translate(cx, cy, 60);
      g.pose().mulPose(com.mojang.math.Axis.YP.rotation(0.35F * Mth.sin(time * 0.04F)));
      g.pose().scale(1, 1, 0.2F);
      Heart.show(g.pose(), g.bufferSource().getBuffer(SuitTypes.ENERGY), c == null ? plain(glow & 0xFFFFFF) : c, 34, time);
      g.pose().popPose();
      g.flush();
      Ink.centre(g, name(picked), cx, y + 146, 1, 0xFFFFFFFF);
      Ink.centre(g, "Tier " + (c == null ? given.get("tier").getAsInt() : c.tier), cx, y + 158, 0.85F, tint);
      boolean have = o.get("have").getAsBoolean();
      String about = !have ? "Carry one to use it" : c == null ? "What the design came with" : o.get("special").getAsBoolean() ? "Uses the one you carry" : "Power x" + c.capacity + "  recharge x" + c.recharge;
      Ink.centre(g, about, cx, y + 170, 0.8F, have ? 0xFFC4D3DF : 0xFFFFB060);
      }
      for (int i = 0; i < 2; i++) {
         int top = y + 42 + i * 50;
         Ink.text(g, i == 0 ? "PRIMARY FIRE" : "SECONDARY FIRE", x + 244, top - 10, 0.75F, tint);
         g.fill(x + 262, top, x + 334, top + 20, 0x50000000);
         Ink.centre(g, (i == 0 ? one : two).label, x + 298, top + 7, 0.85F, 0xFFFFFFFF);
         g.fill(x + 264, top + 17, x + 332, top + 19, (i == 0 ? one : two) == Weapon.NONE ? 0xFF3A4450 : shade(i));
      }
      Ink.text(g, "FLIGHT FIRE", x + 244, y + 143, 0.75F, tint);
      for (int i = 0; i < 3; i++) {
         int top = swatches(i), own = i == 2 ? JET : glow;
         for (int k = 0; k < TINTS.length; k++) {
            int left = x + 244 + Math.round(k * 10.8F);
            boolean on = tints[i] == TINTS[k], over = swatch(mx, my) == i * 100 + k;
            g.fill(left, top, left + 10, top + 9, on ? 0xFFFFFFFF : over ? 0xFF9FB0C0 : 0xFF202830);
            g.fill(left + 1, top + 1, left + 9, top + 8, 0xFF000000 | (TINTS[k] < 0 ? own : TINTS[k]));
            if (TINTS[k] < 0) {
               Ink.centre(g, "S", left + 5, top + 2, 0.7F, 0xFF000000);
            }
         }
      }
      Ink.text(g, "S = the suit's own", x + 244, y + 167, 0.75F, 0xFF93A1B0);
   }

   /** Both shots and the jets, across the left of the panel in their colours. */
   private void show(GuiGraphics g, float time) {
      for (int i = 0; i < 3; i++) {
         Weapon w = i == 0 ? one : i == 1 ? two : Weapon.FLAME;
         int c = shade(i), top = y + 46 + i * 54, left = x + 20, right = x + 226;
         Ink.text(g, i == 2 ? "FLIGHT: Jets" : (i == 0 ? "PRIMARY: " : "SECONDARY: ") + w.label, left, top - 18, 0.9F, 0xFFC4D3DF);
         g.fill(left, top - 8, right, top + 20, 0x60000000);
         if (w == Weapon.NONE) {
            continue;
         }
         int mid = top + 6;
         if (w == Weapon.BEAM) {
            g.fill(left + 8, mid - 3, right, mid + 3, Ink.fade(c, 0.35F));
            g.fill(left + 8, mid - 1, right, mid + 1, 0xFFFFFFFF);
            for (int k = 0; k < 6; k++) {
               int at = left + 8 + (int)((time * 3 + k * 33) % (right - left - 20));
               g.fill(at, mid - 2, at + 9, mid + 2, c);
            }
         } else {
            int n = w == Weapon.ROTARY ? 6 : w == Weapon.FLAME ? 26 : 2, run = right - left - 40;
            for (int k = 0; k < n; k++) {
               float at = (time * (w == Weapon.FLAME ? 2.4F : 5) + k * run / (float)n) % run / run;
               int px = left + 10 + (int)(at * run);
               if (w == Weapon.FLAME) {
                  int big = 2 + (int)(at * 7), dy = (int)(at * 7 * Mth.sin(k * 2.4F + time * 0.1F));
                  g.fill(px, mid - big / 2 + dy, px + big, mid + big / 2 + 1 + dy, Ink.fade(at < 0.2F ? 0xFFFFFFFF : c, 0.9F * (1 - at)));
               } else {
                  int tall = w == Weapon.ROTARY ? 1 : 3, wide = w == Weapon.ROTARY ? 10 : 26;
                  for (int q = 0; q < 5; q++) {
                     g.fill(px + q * wide / 5, mid - tall * (q + 1) / 5, px + (q + 1) * wide / 5, mid + tall * (q + 1) / 5 + 1, Ink.fade(c, 0.2F * (q + 1)));
                  }
                  g.fill(px + wide * 3 / 5, mid, px + wide + 2, mid + 1, 0xFFFFFFFF);
               }
            }
         }
      }
   }

   static CoreSpec plain(int colour) {
      JsonObject o = new JsonObject();
      o.addProperty("name", "Core");
      o.addProperty("colour", Spec.hex(colour));
      o.addProperty("shape", "circle");
      o.addProperty("design", "rings");
      return new CoreSpec(o);
   }

   @Override
   public boolean isPauseScreen() {
      return false;
   }
}
