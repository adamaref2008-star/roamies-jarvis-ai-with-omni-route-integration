package dev.skyforge.ai.heart;

import dev.skyforge.suit.Suit;
import java.util.ArrayList;
import java.util.List;
import net.minecraft.core.component.DataComponents;
import net.minecraft.world.item.component.ItemContainerContents;
import net.minecraft.world.item.enchantment.EnchantmentEffectComponents;
import net.minecraft.world.item.enchantment.EnchantmentHelper;
import dev.skyforge.deploy.NovaSeedItem;
import dev.skyforge.power.CoreItem;
import dev.skyforge.power.PowerSystem;
import dev.skyforge.registry.ModContent;
import dev.skyforge.suit.SuitHelper;
import net.minecraft.server.level.ServerPlayer;
import net.minecraft.world.InteractionResult;
import net.minecraft.world.entity.EquipmentSlot;
import net.minecraft.world.entity.LivingEntity;
import net.minecraft.world.item.ItemStack;
import net.neoforged.bus.api.IEventBus;
import net.neoforged.neoforge.common.NeoForge;
import net.neoforged.neoforge.event.entity.player.PlayerInteractEvent;
import net.neoforged.neoforge.network.event.RegisterPayloadHandlersEvent;
import top.theillusivec4.curios.api.CuriosApi;

/** The heart slot (a Curios slot): whatever core sits in it calls your suit. */
public final class Heart {
   public static final String SLOT = "heart";

   private Heart() {
   }

   public static void register(IEventBus bus) {
      bus.addListener((RegisterPayloadHandlersEvent e) -> e.registrar("1").playToServer(HeartKey.TYPE, HeartKey.CODEC, (key, ctx) -> {
         if (ctx.player() instanceof ServerPlayer p) {
            if (key.what() == 2) {
               Calls.remote(p);
            } else if (key.what() == 1) {
               Calls.call(p);
            } else {
               Calls.takeOff(p);
            }
         }
      }).playToClient(RemoteLink.TYPE, RemoteLink.CODEC, (link, ctx) -> RemoteState.take(link)));
      NeoForge.EVENT_BUS.addListener(Heart::use);
      Calls.listen();
      Guardian.listen();
      Remote.listen();
      Party.listen();
      HallKit.listen();
   }

   public static ItemStack get(LivingEntity e) {
      return CuriosApi.getCuriosInventory(e).flatMap(c -> c.getStacksHandler(SLOT)).filter(h -> h.getSlots() > 0).map(h -> h.getStacks().getStackInSlot(0)).orElse(ItemStack.EMPTY);
   }

   /** False when there is no such slot, so nothing is ever lost to it. */
   public static boolean set(LivingEntity e, ItemStack stack) {
      return CuriosApi.getCuriosInventory(e).flatMap(c -> c.getStacksHandler(SLOT)).filter(h -> h.getSlots() > 0).map(h -> {
         h.getStacks().setStackInSlot(0, stack);
         return true;
      }).orElse(false);
   }

   /** Using a core with no suit on puts it in the heart slot. */
   private static void use(PlayerInteractEvent.RightClickItem e) {
      var p = e.getEntity();
      ItemStack held = e.getItemStack();
      // using a Guard Core sends out a guard, so that one needs a sneak
      boolean guard = held.is(dev.skyforge.ai.gear.Gear.GUARD_CORE.get());
      if (!(held.getItem() instanceof CoreItem || held.getItem() instanceof NovaSeedItem || guard) || p.isShiftKeyDown() != guard || SuitHelper.active(p) != null && !Jets.only(p) || !get(p).isEmpty()) {
         return;
      }
      if (p instanceof ServerPlayer sp) {
         if (!set(p, held.copyWithCount(1))) {
            return;
         }
         held.consume(1, p);
         PowerSystem.sound(sp, ModContent.CORE_INSERT.get(), 0.8F, 1.3F);
         PowerSystem.message(sp, Jets.only(p) ? "Core in your heart slot, jets powered" : "Core in your heart slot - press X to call your suit");
      }
      e.setCancellationResult(InteractionResult.sidedSuccess(p.level().isClientSide));
      e.setCanceled(true);
   }

   /** A folded nano suit goes home to the heart. */
   public static void home(ServerPlayer p) {
      ItemStack chest = p.getItemBySlot(EquipmentSlot.CHEST);
      if (chest.getItem() instanceof NovaSeedItem && get(p).isEmpty() && set(p, chest.copy())) {
         p.setItemSlot(EquipmentSlot.CHEST, ItemStack.EMPTY);
      }
   }

   /** An empty nano reactor in the heart, waiting for its suit to come back. */
   public static boolean waiting(LivingEntity e) {
      ItemStack heart = get(e);
      return heart.getItem() instanceof NovaSeedItem && NovaSeedItem.contents(heart).isEmpty();
   }

   /** The nano suit flows back into the reactor in the heart. True if it did. */
   public static boolean fold(ServerPlayer p, Suit suit) {
      List<ItemStack> pieces = new ArrayList<>();
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         if (SuitHelper.worn(p, slot) == suit) {
            if (EnchantmentHelper.has(p.getItemBySlot(slot), EnchantmentEffectComponents.PREVENT_ARMOR_CHANGE)) {
               PowerSystem.message(p, "Something you're wearing won't come off");
               return false;
            }
            pieces.add(p.getItemBySlot(slot).copy());
         }
      }
      boolean spare = false;
      for (ItemStack piece : pieces) {
         spare |= piece.remove(ModContent.FROM_REACTOR.get()) != null;
      }
      ItemStack full = get(p).copy();
      full.set(DataComponents.CONTAINER, ItemContainerContents.fromItems(pieces));
      if (!set(p, full)) {
         return false;
      }
      PowerSystem.setFlying(p, false);
      for (EquipmentSlot slot : SuitHelper.ARMOR) {
         if (SuitHelper.worn(p, slot) == suit) {
            p.setItemSlot(slot, ItemStack.EMPTY);
         }
      }
      if (spare) {                                       // it had come out of a second reactor: that one goes back to its owner
         ItemStack other = new ItemStack(ModContent.NOVA_SEED.get());
         if (!p.getInventory().add(other)) {
            p.drop(other, false);
         }
      }
      p.serverLevel().sendParticles(ModContent.MOTE.get(), p.getX(), p.getY() + 1.2, p.getZ(), 30, 0.2, 0.2, 0.2, 0.12);
      PowerSystem.sound(p, ModContent.NANO.get(), 1.2F, 0.8F);
      PowerSystem.message(p, suit.displayName + " folded back into your heart");
      return true;
   }

   /** Suits up from a nano reactor in the heart. */
   static void nano(ServerPlayer p) {
      ItemStack seed = get(p).copy(), old = p.getItemBySlot(EquipmentSlot.CHEST);
      set(p, ItemStack.EMPTY);
      p.setItemSlot(EquipmentSlot.CHEST, seed);
      if (NovaSeedItem.toggle(p)) {
         ItemStack shell = seed.copy(), chest = p.getItemBySlot(EquipmentSlot.CHEST);
         shell.remove(DataComponents.CONTAINER);
         if (chest.has(ModContent.FROM_REACTOR.get()) && set(p, shell)) {      // the reactor stays in the heart; the suit no longer carries one of its own
            chest.remove(ModContent.FROM_REACTOR.get());
         }
         if (!old.isEmpty() && !p.getInventory().add(old)) {
            p.drop(old, false);
         }
      } else {
         p.setItemSlot(EquipmentSlot.CHEST, old);
         set(p, seed);
      }
   }
}
