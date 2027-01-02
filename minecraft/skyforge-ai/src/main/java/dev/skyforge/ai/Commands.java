package dev.skyforge.ai;

import com.google.gson.JsonArray;
import com.google.gson.JsonObject;
import com.mojang.logging.LogUtils;
import dev.skyforge.ai.forge.Forge;
import dev.skyforge.ai.forge.ForgeClient;
import dev.skyforge.client.ClientState;
import dev.skyforge.client.FlightController;
import dev.skyforge.client.Fx;
import dev.skyforge.client.Hud;
import dev.skyforge.compat.Space;
import dev.skyforge.net.Action;
import dev.skyforge.net.PosePayload;
import dev.skyforge.net.StatusPayload;
import dev.skyforge.suit.Suit;
import dev.skyforge.suit.SuitHelper;
import java.util.Comparator;
import java.util.List;
import java.util.Locale;
import net.minecraft.client.Minecraft;
import net.minecraft.client.player.LocalPlayer;
import net.minecraft.network.chat.Component;
import net.minecraft.util.Mth;
import net.minecraft.world.effect.MobEffects;
import net.minecraft.world.entity.Entity;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.entity.monster.Enemy;
import net.minecraft.world.phys.Vec3;

/** What the assistant can do with the suit, and what it is told about it. Client thread only. */
final class Commands {
   private static final String[] AROUND = {"ahead", "ahead right", "right", "behind right", "behind", "behind left", "left", "ahead left"};
   private static boolean scanning;                 // Skyforge keeps this private; we follow our own switches
   private static int firing;
   private static int clock;
   private static String sent = "";

   private Commands() {
   }

   static void linkMade() {
      sent = "";
      tell("§6[Suit Link]§r " + Link.name + " is online.");
   }

   static void linkLost() {
      release();
      tell("§6[Suit Link]§r Disconnected. The suit's own voice is back.");
   }

   static void leftWorld() {
      release();
      sent = "";
      JsonObject o = new JsonObject();
      o.addProperty("t", "state");
      o.addProperty("world", false);
      Link.send(o);
   }

   private static void release() {
      Autopilot.stop();
      if (firing > 0 && Minecraft.getInstance().player != null) {
         FlightController.send(Action.FIRE_RELEASE);
      }
      firing = 0;
   }

   private static void tell(String text) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p != null) {
         p.displayClientMessage(Component.literal(text), false);
      }
   }

   static void tick() {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null) {
         return;
      }
      NanoPilot.keys(p);
      Trip.tick();
      Notices.tick(p);
      if (firing > 0 && --firing == 0) {
         FlightController.send(Action.FIRE_RELEASE);
      }
      if (Link.up() && ++clock % 10 == 0) {
         JsonObject o = state(p);
         String now = o.toString();
         if (!now.equals(sent)) {
            sent = now;
            Link.send(o);
         }
      }
   }

   static void receive(JsonObject o) {
      String type = o.has("t") ? o.get("t").getAsString() : "";
      if (type.equals("say")) {
         say(o);
      } else if (type.equals("do")) {
         if (forge(o)) {
            return;                                // the server answers this one, in answered()
         }
         JsonObject back = new JsonObject();
         back.addProperty("t", "done");
         back.addProperty("id", o.get("id").getAsInt());
         try {
            LocalPlayer p = Minecraft.getInstance().player;
            back.addProperty("text", p == null ? "They are not in a world yet."
               : !p.isAlive() ? "They are on the respawn screen."
               : act(p, text(o, "action"), text(o, "what"), number(o, "amount", 0), o));
         } catch (Exception e) {
            LogUtils.getLogger().warn("[Suit Link] order failed", e);
            back.addProperty("text", "The suit could not do that (" + e.getClass().getSimpleName() + ").");
         }
         Link.send(back);
      }
   }

   private static boolean forge(JsonObject o) {
      if (Minecraft.getInstance().player == null || !text(o, "action").equals("forge") || !o.has("forge")) {
         return false;
      }
      int id = o.get("id").getAsInt();
      if (!ForgeClient.ready()) {
         answered(id, "This server does not have this version of Skyforge, so nothing new can be made here.");
      } else if (o.getAsJsonObject("forge").get("op").getAsString().equals("schematic")) {
         dev.skyforge.ai.house.Drafts.asked(id, o.getAsJsonObject("forge"), Commands::answered);
      } else if (o.getAsJsonObject("forge").get("op").getAsString().equals("open")) {
         ForgeClient.open();
         answered(id, "The forge is open. " + Forge.list());
      } else {
         ForgeClient.ask(id, o.getAsJsonObject("forge"));
      }
      return true;
   }

   static void answered(int id, String text) {
      JsonObject back = new JsonObject();
      back.addProperty("t", "done");
      back.addProperty("id", id);
      back.addProperty("text", text);
      Link.send(back);
   }

   /** "lines" is the short version for the helmet; "text" is all of it, for the chat box. */
   private static void say(JsonObject o) {
      LocalPlayer p = Minecraft.getInstance().player;
      if (p == null) {
         return;
      }
      boolean helmet = SuitHelper.active(p) != null && SuitHelper.powered(p) && SuitHelper.worn(p, EquipmentSlot.HEAD) != null;
      if (helmet && o.has("lines")) {
         Link.makeWay();
         o.getAsJsonArray("lines").forEach(line -> Link.show(line.getAsString()));
      }
      if (!helmet || (o.has("chat") && o.get("chat").getAsBoolean())) {
         tell("§6[" + Link.name + "]§r " + o.get("text").getAsString());
      }
   }

   private static String text(JsonObject o, String key) {
      return o.has(key) && o.get(key).isJsonPrimitive() ? o.get(key).getAsString().strip().toLowerCase(Locale.ROOT) : "";
   }

   private static double number(JsonObject o, String key, double other) {
      try {
         return o.has(key) ? o.get(key).getAsDouble() : other;
      } catch (RuntimeException e) {
         return other;
      }
   }

   private static String order(Action a, int arg, String said) {
      FlightController.send(a, arg);
      return said;
   }

   private static String act(LocalPlayer p, String action, String what, double amount, JsonObject o) {
      Suit suit = SuitHelper.active(p);
      StatusPayload s = ClientState.status;
      PosePayload pose = ClientState.POSES.get(p.getId());
      boolean flying = FlightController.flying(p);
      boolean off = what.equals("off") || what.equals("close") || what.equals("closed");
      boolean on = what.equals("on") || what.equals("open");

      // these work without a suit on
      switch (action) {
         case "stop":
            release();
            return "Stopped. The pilot has the controls.";
         case "suit_up":
            return suitUp(p, suit, s, what);
         case "autopilot":
            return off || what.equals("stop") ? NanoPilot.off(p) : NanoPilot.on() ? "It is already on: " + NanoPilot.doing() + "." : NanoPilot.begin(p);
         case "remote":
            if (dev.skyforge.ai.heart.RemoteState.on()) {
               boolean stay = what.contains("auto") || what.contains("stay");
               if (!off && !stay) {
                  return "They are already flying a suit from afar.";
               }
               NanoPilot.hush();
               dev.skyforge.ai.forge.ForgeClient.ask(-1, "remote", stay ? "stay" : "home");
               return stay ? "They are home, and the suit fights on by itself." : "Closing the link. They wake up where their body sits.";
            }
            if (off) {
               return "No link is open.";
            }
            if (what.isEmpty() || what.equals("on") || what.equals("list")) {
               dev.skyforge.ai.heart.HeartClient.remote(true);
               return "The list of their suits is open in the game. They pick one, or tell you its name.";
            }
            boolean alone = what.startsWith("auto");
            dev.skyforge.ai.forge.ForgeClient.ask(0, "remote", (alone ? "auto:" : "fly:") + (alone ? what.replaceFirst("^auto(pilot)?[: ]*", "") : what));
            return "Asked for it. The game shows if it worked; it needs a core in the heart slot that can run that suit.";
         case "guardian":
            dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "guardian:" + (off ? 0 : 1));
            return off ? "The suit no longer comes by itself." : "The suit comes by itself when they fall or drop below half health.";
         case "attack", "autobuild":
            dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", (action.equals("attack") ? "attack" : "build") + ":" + (off ? 0 : 1));
            return "The autopilot's " + (action.equals("attack") ? "attacking" : "building") + " is " + (off ? "off." : "on.");
         case "planet":
            return Trip.start(p, what);
         case "map":
            Minecraft.getInstance().setScreen(new dev.skyforge.ai.view.StarMap());
            return "The star map is open.";
         case "nano":
            return order(Action.NANO, 0, "Nano suit toggled.");
         default:
      }
      if (suit == null) {
         return "They are not wearing a suit. Stored suits: " + names(s) + ".";
      }
      if (action.equals("store")) {
         release();
         return order(Action.STORE, 0, "Asked the suit to fold away. It needs a Suit Beacon or a Workshop nearby.");
      }
      if (action.equals("core")) {
         return order(Action.CORE, 0, SuitHelper.core(p) == 0 ? "Fitting a power core from the inventory." : "Removing the power core.");
      }
      if (!SuitHelper.powered(p)) {
         return "The suit has no working power core, so it is dead. Say 'core' to fit one from the inventory.";
      }
      boolean armed = SuitHelper.hasWeapons(p), helmet = SuitHelper.worn(p, EquipmentSlot.HEAD) != null;
      if (List.of("fire", "missile", "lance", "weapon", "form").contains(action) && !armed) {
         return "This suit's weapons need its chest piece or thrusters fitted.";
      }
      if (List.of("lock", "visor", "night_vision", "scan").contains(action) && !helmet) {
         return "That needs the helmet on.";
      }
      switch (action) {
         case "fly":
            if (off) {
               Autopilot.stop();
               return flying ? order(Action.TOGGLE_FLIGHT, 2, "Thrusters off.") : "The thrusters are already off.";
            }
            if (!SuitHelper.canFly(p)) {
               return "This suit can't fly as it is.";
            }
            return p.onGround() ? Autopilot.climb(p, amount > 0 ? Math.min(amount, 200) : 6)
               : flying ? "Already flying." : order(Action.TOGGLE_FLIGHT, 0, "Thrusters on.");
         case "up":
            return Autopilot.climb(p, Mth.clamp(amount == 0 ? 20 : Math.abs(amount), 1, 250));
         case "down":
            return Autopilot.climb(p, -Mth.clamp(amount == 0 ? 15 : Math.abs(amount), 1, 250));
         case "land":
            return Autopilot.land(p);
         case "go":
            if (!o.has("x") || !o.has("z")) {
               return "I need x and z to fly there.";
            }
            return Autopilot.go(p, number(o, "x", 0), number(o, "z", 0), what.isEmpty() ? "x " + (int)number(o, "x", 0) + ", z " + (int)number(o, "z", 0) : what, true);
         case "ahead":
            double far = Mth.clamp(amount == 0 ? 100 : amount, 10, 2000);
            Vec3 way = Vec3.directionFromRotation(0, p.getYRot());
            return Autopilot.go(p, p.getX() + way.x * far, p.getZ() + way.z * far, "a point " + (int)far + " blocks ahead", false);
         case "fire":
            FlightController.send(Action.FIRE_PRESS);
            firing = (int)(Mth.clamp(amount == 0 ? 1.5 : amount, 0.2, 10) * 20);
            return "Firing the " + suit.weapons.get(s.weapon() % suit.weapons.size()).label + " where they are looking.";
         case "missile":
            if (suit.missiles == 0) {
               return "This suit carries no missiles.";
            }
            return s.missiles() == 0 ? "The racks are empty and reloading."
               : order(Action.MISSILE, 0, "Missile away" + (suit.homing && s.targetId() >= 0 ? ", homing on the locked target." : "."));
         case "lance":
            return suit == Suit.COLOSSUS ? order(Action.SLAM, 0, "Ground slam.")
               : suit.lance ? order(Action.LANCE, 0, "Core lance charging.") : "This suit has no core lance.";
         case "lock":
            return order(Action.LOCK, 0, "Trying to lock whatever they are looking at. The next status shows the target.");
         case "weapon":
            return weapon(suit, s, what);
         case "part":
            return part(suit, what);
         case "form":
            return form(suit, s, what);
         case "roll":
            return flying && FlightController.gear() > 0 ? order(Action.ROLL, what.equals("left") ? -1 : 1, "Rolling.") : "A roll needs boost speed.";
         case "visor":
            boolean open = pose != null && (pose.flags() & PosePayload.VISOR_OPEN) != 0;
            return (open && on) || (!open && off) ? "The faceplate is already " + (open ? "open." : "closed.")
               : order(Action.VISOR, 0, open ? "Faceplate closed." : "Faceplate open.");
         case "night_vision":
            boolean lit = p.hasEffect(MobEffects.NIGHT_VISION);
            return (lit && on) || (!lit && off) ? "Night vision is already " + (lit ? "on." : "off.")
               : order(Action.NIGHT_VISION, 0, lit ? "Night vision off." : "Night vision on.");
         case "scan":
            if ((scanning && on) || (!scanning && off)) {
               return "The wide scan is already " + (scanning ? "on." : "off.");
            }
            scanning = !scanning;
            Link.quietly(Hud::toggleScan);
            return scanning ? "Wide scan on: every living thing is marked." : "Wide scan off.";
         case "navigate":
            if (!Space.isOrbit(p.level())) {
               return "Orbital jumps only work from orbit.";
            }
            for (int i = 0; i < Space.DESTINATIONS.size(); i++) {
               Space.Destination d = Space.DESTINATIONS.get(i);
               if (d.name().equalsIgnoreCase(what)) {
                  return suit.spaceTier() < d.tier() ? d.name() + " is out of this suit's range." : order(Action.NAVIGATE, i, "Jumping to " + d.name() + ".");
               }
            }
            return "Destinations: " + String.join(", ", Space.DESTINATIONS.stream().map(Space.Destination::name).toList()) + ".";
         default:
            return "The suit has no order called '" + action + "'.";
      }
   }

   private static String suitUp(LocalPlayer p, Suit worn, StatusPayload s, String what) {
      List<String> hangar = s.hangar();
      if (hangar.isEmpty()) {
         return "No suits are stored. They store one by sneaking and using a Suit Beacon while wearing it.";
      }
      int pick = what.isEmpty() ? hangar.size() - 1 : -1;
      for (int i = 0; i < hangar.size() && pick < 0; i++) {
         Suit k = Suit.byId(hangar.get(i));
         if (k != null && (k.id.equals(what) || k.displayName.toLowerCase(Locale.ROOT).contains(what))) {
            pick = i;
         }
      }
      if (pick < 0) {
         return "There is no '" + what + "' stored. Stored suits: " + names(s) + ".";
      }
      if (worn != null) {
         return "They are already wearing the " + worn.displayName + ". Store it first.";
      }
      return order(Action.DEPLOY, pick, "Calling the " + Suit.byId(hangar.get(pick)).displayName + ". It needs a Suit Beacon in the inventory or a Workshop nearby.");
   }

   private static String weapon(Suit suit, StatusPayload s, String what) {
      int count = suit.weapons.size(), now = s.weapon() % count, steps = 1;
      if (!suit.nano() && (what.contains("shoulder") || what.contains("transform") || dev.skyforge.ai.arms.Gun.named(what) != null && !what.contains("rotary") && !what.contains("beam") && !what.contains("pulse") && !what.contains("palm"))) {
         return "Only a nano suit can grow that weapon.";
      }
      var shoulder = what.contains("shoulder") ? dev.skyforge.ai.arms.Shoulder.Kind.named(what) : null;
      if (shoulder != null && dev.skyforge.ai.forge.ForgeClient.ready()) {
         dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "shoulder:" + shoulder.ordinal());
         return shoulder == dev.skyforge.ai.arms.Shoulder.Kind.NONE ? "The shoulder weapon is folding away." : shoulder.label + " on the shoulder. " + shoulder.about;
      }
      if (what.contains("transform") && dev.skyforge.ai.forge.ForgeClient.ready()) {
         var me = net.minecraft.client.Minecraft.getInstance().player;
         dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "turn:-1");
         return "The blaster is turning into the " + (dev.skyforge.ai.arms.Guns.of(me).form() ? dev.skyforge.ai.arms.Guns.base(me) : dev.skyforge.ai.arms.Guns.into(me)).label + ".";
      }
      dev.skyforge.ai.arms.Gun gun = what.isEmpty() || what.contains("rotary") && !what.contains("barrel") || what.contains("cutting") ? null : dev.skyforge.ai.arms.Gun.named(what);
      int pulse = suit.weapons.indexOf(dev.skyforge.suit.Weapon.PULSE);
      if (gun != null && pulse >= 0 && suit.nano() && dev.skyforge.ai.forge.ForgeClient.ready()) {
         dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "gun:" + gun.ordinal());
         return gun.label + " is unfolding on the forearm. " + gun.about;
      }
      if (count < 2) {
         return "This suit has one weapon: " + suit.weapons.get(0).label + ".";
      }
      if (!what.isEmpty()) {
         steps = -1;
         for (int i = 0; i < count; i++) {
            if (suit.weapons.get(i).label.toLowerCase(Locale.ROOT).contains(what)) {
               steps = Math.floorMod(i - now, count);
               break;
            }
         }
         if (steps < 0) {
            return "This suit has: " + String.join(", ", suit.weapons.stream().map(w -> w.label).toList()) + ".";
         }
      }
      for (int i = 0; i < steps; i++) {
         FlightController.send(Action.CYCLE_WEAPON);
      }
      return suit.weapons.get((now + steps) % count).label + " selected.";
   }

   private static String part(Suit suit, String what) {
      if (!suit.nano()) {
         return "Only a nano suit's weapons can be rebuilt.";
      }
      var made = dev.skyforge.ai.arms.Guns.build(net.minecraft.client.Minecraft.getInstance().player);
      if (what.isEmpty()) {
         return "On it now: " + String.join(", ", java.util.Arrays.stream(dev.skyforge.ai.arms.Parts.Slot.values()).map(k -> k.label + " " + made.part(k).label).toList()) + ".";
      }
      var part = dev.skyforge.ai.arms.Parts.named(what);
      if (part == null) {
         return "The parts are: " + String.join("; ", java.util.Arrays.stream(dev.skyforge.ai.arms.Parts.Slot.values()).map(k -> k.label + ": " + String.join(", ", k.all().stream().map(q -> q.label).toList())).toList()) + ".";
      }
      if (!dev.skyforge.ai.forge.ForgeClient.ready()) {
         return "This server doesn't have the suit forge.";
      }
      dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", "part:" + (part.slot.ordinal() * 8 + part.index()));
      return part.slot.label + ": " + part.label + ". " + part.about + (part.fits(made.gun()) ? "" : " It doesn't fit the " + made.gun().label + ", so it waits for a weapon it does fit.");
   }

   private static String form(Suit suit, StatusPayload s, String what) {
      if (!suit.nano()) {
         return "Only a nano suit can grow other weapons.";
      }
      var gun = what.contains("standard") || what.contains("normal") ? dev.skyforge.ai.arms.Gun.PALM : what.equals("cannon") ? dev.skyforge.ai.arms.Gun.CANNON : dev.skyforge.ai.arms.Gun.named(what);
      if (!what.isEmpty() && gun == null) {
         return "The arm can turn into: " + String.join(", ", java.util.Arrays.stream(dev.skyforge.ai.arms.Gun.values()).filter(dev.skyforge.ai.arms.Gun::form).map(g -> g.label).toList()) + ".";
      }
      dev.skyforge.ai.forge.ForgeClient.ask(-1, "style", gun == null ? "cycle:0" : "gun:" + gun.ordinal());
      return gun == null ? "The arm is turning into its next weapon." : gun.label + " is forming on the arm.";
   }

   private static String names(StatusPayload s) {
      return s.hangar().isEmpty() ? "none" : String.join(", ", s.hangar().stream().map(Suit::byId).filter(k -> k != null).map(k -> k.displayName).toList());
   }

   private static JsonObject state(LocalPlayer p) {
      Minecraft mc = Minecraft.getInstance();
      Suit suit = SuitHelper.active(p);
      StatusPayload s = ClientState.status;
      JsonObject o = new JsonObject();
      o.addProperty("t", "state");
      o.addProperty("world", true);
      o.addProperty("player", p.getGameProfile().getName());
      o.addProperty("where", mc.getSingleplayerServer() != null ? "world " + mc.getSingleplayerServer().getWorldData().getLevelName()
         : mc.getCurrentServer() != null ? "server " + mc.getCurrentServer().ip : "");
      o.addProperty("paused", mc.isPaused());
      o.addProperty("health", Math.round(p.getHealth()));
      o.addProperty("max_health", Math.round(p.getMaxHealth()));
      o.addProperty("food", p.getFoodData().getFoodLevel());
      o.addProperty("x", p.getBlockX());
      o.addProperty("y", p.getBlockY());
      o.addProperty("z", p.getBlockZ());
      o.addProperty("dimension", p.level().dimension().location().getPath());
      o.addProperty("planet", dev.skyforge.ai.space.Stars.world(p.level()));
      o.addProperty("night", p.level().getDayTime() % 24000 > 13000);
      o.addProperty("raining", p.level().isRaining());
      o.addProperty("autopilot", Autopilot.status());
      o.addProperty("outside", (int)Math.round(dev.skyforge.ai.space.Climate.outside(p) / 5) * 5 + " C");
      o.addProperty("free_slots", (int)p.getInventory().items.stream().filter(net.minecraft.world.item.ItemStack::isEmpty).count());
      if (suit != null) {
         boolean powered = SuitHelper.powered(p);
         o.addProperty("suit", suit.displayName);
         o.addProperty("suit_powered", powered);
         o.addProperty("full_set", SuitHelper.fullSet(p, suit));
         o.addProperty("helmet", SuitHelper.worn(p, EquipmentSlot.HEAD) != null);
         o.addProperty("plating_percent", Math.round(Fx.integrity(p) * 100));
         o.addProperty("flying", FlightController.flying(p));
         if (powered) {
            o.addProperty("power_percent", Math.round(100 * s.energy() / Math.max(1, s.capacity())));
            o.addProperty("heat_percent", Math.round(s.heat()));
            o.addProperty("ice_percent", Math.round(s.frost()));
            o.addProperty("overheated", s.overheated());
            o.addProperty("iced", s.iced());
            o.addProperty("missiles", s.missiles());
            o.addProperty("missiles_max", suit.missiles);
            o.addProperty("weapon", suit.weapons.get(s.weapon() % suit.weapons.size()).label);
            if (suit.nano()) {
               o.addProperty("form", dev.skyforge.ai.arms.Guns.of(p).label);
            }
         }
         Entity target = s.targetId() >= 0 ? p.level().getEntity(s.targetId()) : null;
         if (target != null) {
            o.addProperty("target", describe(p, target));
         }
      }
      if (dev.skyforge.ai.gear.Body.resized(p)) {
         o.addProperty("size", p.getScale() < 1 ? "shrunk by the Scale module" : "giant from the Scale module");
      }
      if (dev.skyforge.ai.gear.Body.toxin > 0) {
         o.addProperty("core_toxin_percent", dev.skyforge.ai.gear.Body.toxin);
      }
      if (suit != null) {
         o.addProperty("suit_powers", String.join(", ", Forge.powers(p).stream().map(k -> k.name() + " (" + k.when() + ")").toList()));
      }
      o.addProperty("designs", Forge.list());
      o.addProperty("stored_suits", names(s));
      JsonArray near = new JsonArray();
      p.level().getEntitiesOfClass(LivingEntity.class, p.getBoundingBox().inflate(32), e -> e != p && e.isAlive() && e instanceof Enemy)
         .stream().sorted(Comparator.comparingDouble(p::distanceToSqr)).limit(6).forEach(e -> near.add(describe(p, e)));
      o.add("hostiles", near);
      return o;
   }

   private static String describe(LocalPlayer p, Entity e) {
      float yaw = (float)(Mth.atan2(e.getZ() - p.getZ(), e.getX() - p.getX()) * Mth.RAD_TO_DEG) - 90;
      int k = Math.floorMod(Math.round(Mth.wrapDegrees(yaw - p.getYRot()) / 45), 8);
      return e.getName().getString() + ", " + (int)(p.distanceTo(e) / 4) * 4 + " blocks " + AROUND[k];
   }
}
